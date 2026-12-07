"""Resolvedor DNS bloqueador de anúncios para Raspberry Pi Pico W.

Copie este arquivo e blocklist.bin para a Pico W. Configure SSID/PASSWORD,
reinicie a placa e configure o roteador/dispositivos para usar o IP impresso
como DNS. As consultas são aceitas somente de clientes da sub-rede local.
"""

import gc
import hashlib
import machine
import socket
import struct
import time

import network


SSID = "RESIDENCIAL51"
PASSWORD = "SUA_SENHA"
DNS_PORT = 53
UPSTREAM_DNS = "1.1.1.1"
UPSTREAM_PORT = 53
UPSTREAM_TIMEOUT = 2
BLOCKLIST_PATH = "blocklist.bin"
HASH_SIZE = 5
MAX_PACKET_SIZE = 1232
GC_EVERY_PACKETS = 32
DNS_SOCKET_TIMEOUT = 0.05
WIFI_BLINK_INTERVAL_MS = 250
BLOCK_LED_PULSE_MS = 60


def set_led(led, enabled):
    # Cátodo comum: nível alto acende o LED.
    led.value(1 if enabled else 0)


def init_rgb_leds():
    red = machine.Pin(13, machine.Pin.OUT, value=0)
    green = machine.Pin(11, machine.Pin.OUT, value=0)
    blue = machine.Pin(12, machine.Pin.OUT, value=0)
    return red, green, blue


def ipv4_to_int(address):
    parts = address.split(".")
    if len(parts) != 4:
        raise ValueError("endereço IPv4 inválido")
    value = 0
    for part in parts:
        octet = int(part)
        if not 0 <= octet <= 255:
            raise ValueError("endereço IPv4 inválido")
        value = (value << 8) | octet
    return value


def connect_wifi(leds):
    red, green, blue = leds
    set_led(red, False)
    set_led(green, False)
    set_led(blue, False)

    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if not wlan.isconnected():
        print("Conectando ao Wi-Fi...")
        wlan.connect(SSID, PASSWORD)
        deadline = time.ticks_add(time.ticks_ms(), 30000)
        next_blink = time.ticks_add(time.ticks_ms(), WIFI_BLINK_INTERVAL_MS)
        while not wlan.isconnected() and time.ticks_diff(deadline, time.ticks_ms()) > 0:
            now = time.ticks_ms()
            if time.ticks_diff(now, next_blink) >= 0:
                set_led(blue, not blue.value())
                next_blink = time.ticks_add(now, WIFI_BLINK_INTERVAL_MS)
            time.sleep_ms(20)
    if not wlan.isconnected():
        raise RuntimeError("Não foi possível conectar ao Wi-Fi")

    set_led(blue, False)
    set_led(red, False)
    set_led(green, True)
    config = wlan.ifconfig()
    print("Wi-Fi conectado; IP local: {}".format(config[0]))
    return config[0], config[1]


def parse_question(packet):
    """Retorna ID, flags, domínio, fim da pergunta, tipo e classe."""
    if len(packet) < 12:
        raise ValueError("cabeçalho DNS incompleto")
    transaction_id, flags, questions, _, _, _ = struct.unpack(">HHHHHH", packet[:12])
    if flags & 0x8000 or questions != 1:
        raise ValueError("não é uma consulta DNS com uma pergunta")

    labels = []
    offset = 12
    total_length = 0
    while True:
        if offset >= len(packet):
            raise ValueError("QNAME incompleto")
        length = packet[offset]
        offset += 1
        if length == 0:
            break
        if length & 0xC0 or length > 63 or offset + length > len(packet):
            raise ValueError("rótulo DNS inválido")
        label = packet[offset:offset + length]
        offset += length
        total_length += length + 1
        if total_length > 253:
            raise ValueError("nome DNS longo demais")
        labels.append(label.decode("ascii").lower())

    if not labels or offset + 4 > len(packet):
        raise ValueError("pergunta DNS incompleta")
    qtype, qclass = struct.unpack(">HH", packet[offset:offset + 4])
    domain = ".".join(labels)
    if any(not label for label in labels):
        raise ValueError("nome DNS inválido")
    return transaction_id, flags, domain, offset + 4, qtype, qclass


def is_blocked(blocklist, record_count, target_hash):
    low = 0
    high = record_count - 1
    while low <= high:
        middle = (low + high) // 2
        blocklist.seek(middle * HASH_SIZE)
        current = blocklist.read(HASH_SIZE)
        if len(current) != HASH_SIZE:
            raise OSError("leitura incompleta de blocklist.bin")
        if current == target_hash:
            return True
        if current < target_hash:
            low = middle + 1
        else:
            high = middle - 1
    return False


def make_block_response(packet, parsed):
    transaction_id, query_flags, _, question_end, qtype, qclass = parsed
    # Para tipos não-A ou classes não-IN, responda NODATA sem encaminhar.
    answer_count = 1 if qtype == 1 and qclass == 1 else 0
    response_flags = 0x8000 | 0x0080 | (query_flags & (0x7800 | 0x0100))
    header = struct.pack(">HHHHHH", transaction_id, response_flags, 1, answer_count, 0, 0)
    response = header + packet[12:question_end]
    if answer_count:
        response += b"\xc0\x0c" + struct.pack(">HHI", 1, 1, 60)
        response += struct.pack(">H", 4) + b"\x00\x00\x00\x00"
    return response


def make_servfail(packet, parsed=None):
    if parsed:
        transaction_id, query_flags, _, question_end, _, _ = parsed
        question = packet[12:question_end]
        question_count = 1
    elif len(packet) >= 2:
        transaction_id = struct.unpack(">H", packet[:2])[0]
        query_flags = 0
        question = b""
        question_count = 0
    else:
        return None
    response_flags = 0x8000 | 0x0080 | 0x0002 | (query_flags & (0x7800 | 0x0100))
    return struct.pack(">HHHHHH", transaction_id, response_flags, question_count, 0, 0, 0) + question


def same_lan(client_ip, local_ip, netmask):
    mask = ipv4_to_int(netmask)
    return (ipv4_to_int(client_ip) & mask) == (ipv4_to_int(local_ip) & mask)


def relay_upstream(packet):
    upstream = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        upstream.settimeout(UPSTREAM_TIMEOUT)
        upstream.sendto(packet, (UPSTREAM_DNS, UPSTREAM_PORT))
        response, _ = upstream.recvfrom(MAX_PACKET_SIZE)
        return response
    finally:
        upstream.close()


def is_socket_timeout(error):
    message = str(error).lower()
    return (
        "timed out" in message
        or "timeout" in message
        or (error.args and error.args[0] in (-1, 110, 116))
    )


def serve():
    leds = init_rgb_leds()
    led_red, led_green, _ = leds
    local_ip, netmask = connect_wifi(leds)

    blocklist = open(BLOCKLIST_PATH, "rb")
    blocklist.seek(0, 2)
    file_size = blocklist.tell()
    if file_size % HASH_SIZE:
        blocklist.close()
        raise ValueError("blocklist.bin tem tamanho inválido (não é múltiplo de 5)")
    record_count = file_size // HASH_SIZE
    print("Hashes carregados para busca: {}".format(record_count))

    server = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(("0.0.0.0", DNS_PORT))
        server.settimeout(DNS_SOCKET_TIMEOUT)
        print("Servidor DNS ouvindo na porta {}".format(DNS_PORT))
        handled = 0
        block_pulse_deadline = None

        while True:
            client = None
            packet = None
            parsed = None
            now = time.ticks_ms()
            if (
                block_pulse_deadline is not None
                and time.ticks_diff(now, block_pulse_deadline) >= 0
            ):
                set_led(led_red, False)
                set_led(led_green, True)
                block_pulse_deadline = None

            try:
                packet, client = server.recvfrom(MAX_PACKET_SIZE)
                if not same_lan(client[0], local_ip, netmask):
                    continue

                parsed = parse_question(packet)
                domain = parsed[2]
                target_hash = hashlib.sha256(domain.encode()).digest()[:HASH_SIZE]
                if is_blocked(blocklist, record_count, target_hash):
                    set_led(led_green, False)
                    set_led(led_red, True)
                    block_pulse_deadline = time.ticks_add(
                        time.ticks_ms(), BLOCK_LED_PULSE_MS
                    )
                    server.sendto(make_block_response(packet, parsed), client)
                    print("Bloqueado: {}".format(domain))
                else:
                    try:
                        response = relay_upstream(packet)
                    except OSError:
                        response = make_servfail(packet, parsed)
                    if response:
                        server.sendto(response, client)
            except OSError as error:
                if is_socket_timeout(error):
                    continue
                if packet and client:
                    try:
                        response = make_servfail(packet, parsed)
                        if response:
                            server.sendto(response, client)
                    except OSError as send_error:
                        print("Falha ao enviar resposta de erro: {}".format(send_error))
                print("Falha de socket DNS: {}".format(error))
            except (ValueError, UnicodeError) as error:
                if packet and client:
                    try:
                        response = make_servfail(packet, parsed)
                        if response:
                            server.sendto(response, client)
                    except OSError as send_error:
                        print("Falha ao enviar resposta de erro: {}".format(send_error))
                print("Consulta descartada/falha DNS: {}".format(error))
            finally:
                handled += 1
                if handled % GC_EVERY_PACKETS == 0:
                    gc.collect()
    finally:
        server.close()
        blocklist.close()


if __name__ == "__main__":
    try:
        serve()
    except Exception as error:
        print("Falha fatal no servidor DNS: {}".format(error))

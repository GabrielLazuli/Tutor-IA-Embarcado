# --- CÓDIGO FINAL PARA A RASPBERRY PI PICO W ---

from machine import Pin, SPI, ADC
import st7735
import network
import urequests
import ujson  # ujson é geralmente mais leve que ujson
import time
import framebuf # Importa a biblioteca para o buffer

# --- DEFINIÇÃO DOS PINOS E CONFIGURAÇÕES ---
DC_PIN, CS_PIN, RST_PIN, SCK_PIN, MOSI_PIN = 16, 17, 28, 18, 19
BUTTON_A_PIN, BUTTON_B_PIN = 5, 6
JOYSTICK_X_PIN, JOYSTICK_Y_PIN = 26, 27
ledR, ledG, ledB = Pin(13, Pin.OUT), Pin(11, Pin.OUT), Pin(12, Pin.OUT)

# --- Configuração do Wi-Fi ---
WIFI_SSID = "JALLL"
WIFI_PASSWORD = "2025LLLAJ" 

# --- Configuração do NOSSO Servidor Local ---
# (Certifique-se que este é o IP do seu computador!)
IP_DO_COMPUTADOR = "192.168.8.24" 
PORTA_DA_API = "5000"
URL_API_LOCAL = f"http://{IP_DO_COMPUTADOR}:{PORTA_DA_API}/api/ask"

# --- INICIALIZAÇÃO DO HARDWARE ---
spi = SPI(0, baudrate=20000000, sck=Pin(SCK_PIN), mosi=Pin(MOSI_PIN))
display = st7735.ST7735(spi, dc=Pin(DC_PIN, Pin.OUT), cs=Pin(CS_PIN, Pin.OUT), rst=Pin(RST_PIN, Pin.OUT), width=128, height=160)
button_a, button_b = Pin(BUTTON_A_PIN, Pin.IN, Pin.PULL_UP), Pin(BUTTON_B_PIN, Pin.IN, Pin.PULL_UP)
adc_x, adc_y = ADC(Pin(JOYSTICK_X_PIN)), ADC(Pin(JOYSTICK_Y_PIN))

# --- BUFFER DE TELA ---
buffer = bytearray(128 * 160 * 2)
fb = framebuf.FrameBuffer(buffer, 128, 160, framebuf.RGB565)

# --- CARREGAR IMAGEM DE FUNDO NA MEMÓRIA ---
try:
    with open('fundo.bin', 'rb') as f:
        img_buffer = f.read()
    fundo_fb = framebuf.FrameBuffer(img_buffer, 128, 160, framebuf.RGB565)
    print("Imagem de fundo 'fundo.bin' carregada com sucesso.")
except OSError:
    fundo_fb = None
    print("AVISO: Arquivo 'fundo.bin' não encontrado. Usando fundo preto.")


# --- FUNÇÕES ---
def connect_wifi():
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    wlan.connect(WIFI_SSID, WIFI_PASSWORD)
    fb.fill(st7735.BLACK)
    fb.text("Conectando...", 10, 20, st7735.WHITE)
    display.blit_buffer(buffer)
    while not wlan.isconnected():
        print("Conectando ao Wi-Fi...")
        time.sleep(1)
    print("Conectado! IP:", wlan.ifconfig()[0])
    fb.text("Conectado!", 10, 40, st7735.GREEN)
    display.blit_buffer(buffer)
    ledR.on(); time.sleep(0.5); ledR.off(); time.sleep(1)
    return wlan

def display_multiline_text(text):
    fb.fill(st7735.BLACK)
    max_chars_per_line = 16
    y = 5
    palavras = text.split(' ')
    linha_atual = ""
    for palavra in palavras:
        if len(linha_atual) + len(palavra) + 1 <= max_chars_per_line:
            linha_atual += palavra + " "
        else:
            fb.text(linha_atual, 0, y, st7735.WHITE)
            y += 10
            linha_atual = palavra + " "
            if y >= 150: break
    fb.text(linha_atual, 0, y, st7735.WHITE)
    display.blit_buffer(buffer)

# --- NOVA FUNÇÃO 'ask_gemini' ---
# Esta função agora fala com o SEU servidor Flask, não com o Google
def ask_gemini(prompt):
    headers = {"Content-Type": "application/json"}
    
    # 1. O 'payload' agora é simples, como definimos no nosso servidor
    #    Nosso servidor espera um JSON com a chave "pergunta"
    data = {"pergunta": prompt} 
    
    print(f"Enviando para o servidor local: {prompt}")
    
    try:
        # 2. Converte os dados para o formato JSON
        json_data = ujson.dumps(data)
        
        # 3. Faz o POST para a URL_API_LOCAL (o seu computador)
        response = urequests.post(URL_API_LOCAL, headers=headers, data=json_data)
        
        if response.status_code == 200:
            # 4. A nossa API Flask retorna um JSON simples: {"resposta": "..."}
            content = response.json()['resposta']
            print("\n--- Resposta do Servidor ---\n", content)
            response.close()
            return content
        else:
            # Se o servidor Flask der um erro (ex: 500)
            print(f"Erro no Servidor: {response.status_code}\n{response.text}")
            response.close()
            return "Erro no servidor."
            
    except Exception as e:
        # Se a Pico não conseguir nem conectar ao PC (ex: IP errado, Wi-Fi caiu)
        print(f"Erro de conexao com servidor: {e}")
        return "Erro de conexao."
# --- FIM DA NOVA FUNÇÃO ---


# --- EXECUÇÃO PRINCIPAL ---
# (O seu código original, não foi preciso mudar nada aqui)
connect_wifi()
alfabeto = "QWERTYUIOPASDFGHJKLZXCVBNM<"
tamanho_alfabeto, cursor, frase = len(alfabeto), 0, ""

while True:
    # 1. Desenha o fundo primeiro (imagem ou cor preta)
    if fundo_fb:
        fb.blit(fundo_fb, 0, 0)
    else:
        fb.fill(st7735.BLACK)
    
    # Lógica de movimentação do cursor
    x_val, y_val = adc_x.read_u16(), adc_y.read_u16()
    centro, threshold = 32768, 22000
    if y_val > centro + threshold: cursor = (cursor + 1) % tamanho_alfabeto; time.sleep(0.12)
    elif y_val < centro - threshold: cursor = (cursor - 1) % tamanho_alfabeto; time.sleep(0.12)
    elif x_val > centro + threshold: cursor = (cursor + 10) % tamanho_alfabeto; time.sleep(0.12)
    elif x_val < centro - threshold: cursor = (cursor - 10) % tamanho_alfabeto; time.sleep(0.12)

    # Lógica dos botões
    if button_b.value() == 0:
        letra_selecionada = alfabeto[cursor]
        if letra_selecionada == '<': frase = frase[:-1]
        else: frase += letra_selecionada
        time.sleep(0.2)
        
    if button_a.value() == 0 and frase:
        fb.fill_rect(10, 50, 108, 40, st7735.BLACK)
        fb.rect(8, 48, 112, 44, st7735.WHITE)
        fb.text("Enviando...", 28, 70, st7735.YELLOW)
        display.blit_buffer(buffer)
        
        # A magia acontece aqui! Chama a nossa nova função
        resposta_ia = ask_gemini(f"responda em ate 78 caracteres sem acentuacao: {frase}")
        
        display_multiline_text(resposta_ia)
        time.sleep(10)
        frase = ""
            
    # Desenho do teclado por cima do fundo
    start_x, start_y, char_width, char_height = 5, 10, 11, 12
    for index, letra in enumerate(alfabeto):
        if index < 10: row, col = 0, index
        elif index < 20: row, col = 1, index - 10
        else: row, col = 2, index - 20
        pos_x = start_x + (col * char_width)
        pos_y = start_y + (row * char_height)
        if index == cursor:
            fb.fill_rect(pos_x - 2, pos_y - 2, 12, 12, st7735.RED)
        fb.text(letra, pos_x, pos_y, st7735.WHITE)
        
    # Exibição da frase por cima do fundo
    fb.fill_rect(0, 140, 128, 20, st7735.BLUE)
    if frase:
        fb.text(frase[-16:], 5, 145, st7735.WHITE)
    
    # 2. Copia o buffer final (fundo + teclado) para a tela
    display.blit_buffer(buffer)
    
    time.sleep(0.05)
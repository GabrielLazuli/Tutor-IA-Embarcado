import network
import urequests
import json
import time
from machine import Pin, I2C, PWM, ADC
from ssd1306 import SSD1306_I2C
import framebuf

# --- Configurações de Rede e API ---
WIFI_SSID = "TP-Link_AE90"
WIFI_PASSWORD = "Flamengo10"
# POR FAVOR, SUBSTITUA ESTA CHAVE POR UMA NOVA E MANTENHA-A SEGURA
GEMINI_API_KEY = "AIzaSyDJKbKcGrb89xmOn9punNheSpHJGv4fU5s" 
# URL ATUALIZADA PARA O MODELO QUE FUNCIONA NA SUA PLACA
API_URL = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash-latest:generateContent?key={GEMINI_API_KEY}"

# --- Configuração dos Componentes ---
# Display
I2C_SDA_PIN = 14
I2C_SCL_PIN = 15
i2c = I2C(1, sda=Pin(I2C_SDA_PIN), scl=Pin(I2C_SCL_PIN))
display = SSD1306_I2C(128, 64, i2c)

# Botões
button_a = Pin(5, Pin.IN, Pin.PULL_UP)
button_b = Pin(6, Pin.IN, Pin.PULL_UP)

# Buzzer
buzzer_pin = Pin(10)
buzzer = PWM(buzzer_pin)
buzzer.duty_u16(0)

# Joystick
joystick_y = ADC(Pin(26))

# --- Memória para evitar perguntas repetidas ---
historico_perguntas = []

# --- Funções do Jogo ---

def mostrar_texto_centralizado(linha1, linha2=""):
    display.fill(0)
    pos_x1 = (128 - len(linha1) * 8) // 2
    display.text(linha1, pos_x1, 20)
    if linha2:
        pos_x2 = (128 - len(linha2) * 8) // 2
        display.text(linha2, pos_x2, 35)
    display.show()

def wrap_text(text, max_chars=16):
    words = text.split(' ')
    lines = []
    current_line = ""
    for word in words:
        if len(current_line) + len(word) + 1 <= max_chars:
            current_line += word + " "
        else:
            lines.append(current_line.strip())
            current_line = word + " "
    lines.append(current_line.strip())
    return lines

# --- FUNÇÃO ATUALIZADA PARA A VERSÃO QUE FUNCIONAVA ---
def obter_pergunta_da_ia():
    mostrar_texto_centralizado("A gerar...", "Pergunta...")
    headers = {"Content-Type": "application/json"}
    prompt = 'Crie uma pergunta em portugues de quiz para aprender ingles com 2 opcoes (A e B). A pergunta deve ter no maximo 4 linhas sem acentuacao. Formate a resposta exatamente em JSON assim: {"pergunta": "texto da pergunta aqui", "respostas": ["respA", "respB"], "correta": 0 ou 1}'
    
    # Corpo da requisição da versão que funcionava originalmente
    data = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.7},
        "safetySettings": [
            {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_NONE"},
            {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_NONE"},
            {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_NONE"},
            {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_NONE"}
        ]
    }
    
    raw_content_for_debug = ""
    try:
        # Usa a variável API_URL definida no topo do arquivo
        response = urequests.post(API_URL, headers=headers, data=json.dumps(data))
        response_data = response.json()
        response.close()

        if 'error' in response_data:
            print("Erro da API:", response_data['error']['message'])
            return None

        if 'candidates' not in response_data or not response_data['candidates']:
            print("Resposta invalida (sem 'candidates'):", response_data)
            return None

        raw_content_for_debug = response_data['candidates'][0]['content']['parts'][0]['text']
        
        json_start = raw_content_for_debug.find('{')
        json_end = raw_content_for_debug.rfind('}') + 1

        if json_start != -1 and json_end != 0:
            json_text = raw_content_for_debug[json_start:json_end]
            pergunta_dict = json.loads(json_text)
            
            if isinstance(pergunta_dict.get("pergunta"), list):
                 pergunta_dict["pergunta"] = " ".join(pergunta_dict["pergunta"])
            
            print("Pergunta recebida:", pergunta_dict)
            return pergunta_dict
        else:
            print("JSON nao encontrado na resposta:", raw_content_for_debug)
            return None

    except Exception as e:
        print("Erro ao processar a resposta:", e, "Resposta Bruta:", raw_content_for_debug)
        return None

def tocar_som_errado():
    buzzer.freq(200)
    buzzer.duty_u16(32768)
    time.sleep(0.5)
    buzzer.duty_u16(0)

# --- Loop Principal de Conexão ---
mostrar_texto_centralizado("A conectar", "ao Wi-Fi...")
wifi = network.WLAN(network.STA_IF)
wifi.active(True)
wifi.connect(WIFI_SSID, WIFI_PASS)
max_wait = 15
while not wifi.isconnected() and max_wait > 0:
    time.sleep(1)
    max_wait -= 1
if wifi.isconnected():
    print("Conectado ao Wi-Fi!")
    mostrar_texto_centralizado("Conectado!")
    time.sleep(2)
else:
    mostrar_texto_centralizado("Erro de Wi-Fi")
    while True: pass

# --- Loop de Jogo Principal ---
while True:
    pergunta_atual = None
    tentativas = 0
    while tentativas < 5: 
        nova_pergunta = obter_pergunta_da_ia()
        if nova_pergunta and nova_pergunta.get("pergunta") not in historico_perguntas:
            pergunta_atual = nova_pergunta
            historico_perguntas.append(pergunta_atual["pergunta"])
            if len(historico_perguntas) > 10:
                historico_perguntas.pop(0)
            break
        else:
            print("Pergunta repetida ou inválida, buscando outra...")
            tentativas += 1
            time.sleep(1)
    
    if pergunta_atual:
        linhas_pergunta = wrap_text(pergunta_atual["pergunta"], max_chars=16)
        
        scroll_offset = 0
        redraw_needed = True
        
        while True:
            y_val = joystick_y.read_u16()
            
            # Move para baixo
            if y_val > 55000:
                max_scroll = len(linhas_pergunta) - 4
                if max_scroll < 0: max_scroll = 0
                if scroll_offset < max_scroll:
                    scroll_offset += 1
                    redraw_needed = True
                    time.sleep(0.2)
            
            # Move para cima
            if y_val < 10000:
                if scroll_offset > 0:
                    scroll_offset -= 1
                    redraw_needed = True
                    time.sleep(0.2)

            if redraw_needed:
                display.fill(0)
                for i in range(4):
                    line_index = scroll_offset + i
                    if line_index < len(linhas_pergunta):
                        display.text(linhas_pergunta[line_index], 0, i * 10)
                
                display.text(f"A: {pergunta_atual['respostas'][0]}", 0, 45)
                display.text(f"B: {pergunta_atual['respostas'][1]}", 0, 55)
                display.show()
                redraw_needed = False
            
            resposta_dada = -1
            if button_a.value() == 0: resposta_dada = 0
            if button_b.value() == 0: resposta_dada = 1

            if resposta_dada != -1:
                while button_a.value() == 0 or button_b.value() == 0: time.sleep(0.05)
                
                if resposta_dada == pergunta_atual["correta"]:
                    mostrar_texto_centralizado("Correto!")
                else:
                    tocar_som_errado()
                    mostrar_texto_centralizado("Errado!")
                time.sleep(2)
                break
            
            time.sleep(0.01)
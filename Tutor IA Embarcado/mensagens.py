import http.server
import socketserver
import json
import urllib.parse
import os
import socket

# --- FUNÇÃO MELHORADA PARA OBTER O IP LOCAL ---
def get_local_ip():
    """Tenta encontrar o endereço IP local da máquina de uma forma mais robusta."""
    try:
        # Tenta conectar a um IP externo para descobrir qual interface de rede está a ser usada
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0)
        s.connect(('8.8.8.8', 1)) # Conecta-se a um DNS da Google
        IP = s.getsockname()[0]
        s.close()
        return IP
    except Exception:
        # Se a primeira tentativa falhar, recorre ao método antigo de parsing
        try:
            output = os.popen('ipconfig').read()
            if "Endereço IPv4" in output:
                return output.split("Endereço IPv4. . . . . . . . . . . . . :")[1].split("\n")[0].strip()
            # Fallback para inglês, por segurança
            elif "IPv4 Address" in output:
                return output.split("IPv4 Address. . . . . . . . . . . :")[1].split("\n")[0].strip()
            else:
                return "127.0.0.1" # Retorna localhost se tudo falhar
        except Exception:
            return "127.0.0.1"


# --- CONFIGURAÇÃO ---
PORT = 8000
# Dicionário de ícones. Cada lista representa os 25 pixels da matriz (5x5).
# 1 = pixel aceso (branco), 0 = pixel apagado.
ICONS = {
    "coracao": [
        0, 1, 1, 0, 0,
        1, 1, 1, 1, 0,
        1, 1, 1, 1, 0,
        0, 1, 1, 0, 0,
        0, 0, 0, 0, 0,
    ],
    "sorriso": [
        1, 1, 0, 1, 1,
        1, 1, 0, 1, 1,
        0, 0, 0, 0, 0,
        1, 0, 0, 0, 1,
        0, 1, 1, 1, 0,
    ],
    "seta": [
        0, 0, 1, 0, 0,
        0, 1, 1, 1, 0,
        1, 1, 1, 1, 1,
        0, 0, 1, 0, 0,
        0, 0, 1, 0, 0,
    ],
    "off": [0]*25 # Ícone especial para apagar a matriz
}
# Variável global para guardar o último comando enviado
ultimo_comando_enviado = {"text": "Aguardando...", "icon_name": "off", "icon_data": ICONS["off"]}

# --- LÓGICA DO SERVIDOR ---
class NotificationHandler(http.server.SimpleHTTPRequestHandler):
    # Lida com os pedidos GET (carregar a página principal)
    def do_GET(self):
        # A placa irá chamar este endpoint para obter o comando mais recente
        if self.path == '/get_command':
            self.send_response(200)
            self.send_header("Content-type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(ultimo_comando_enviado).encode('utf-8'))
        else:
            # Envia a página HTML principal para o navegador
            self.send_response(200)
            self.send_header("Content-type", "text/html")
            self.end_headers()
            self.wfile.write(self.get_html_content().encode('utf-8'))

    # Lida com os pedidos POST (quando o formulário do site é enviado)
    def do_POST(self):
        global ultimo_comando_enviado
        if self.path == '/send_notification':
            content_length = int(self.headers['Content-Length'])
            post_data = self.rfile.read(content_length).decode('utf-8')
            params = urllib.parse.parse_qs(post_data)

            texto_mensagem = params.get('message', [''])[0]
            nome_icone = params.get('icon', ['off'])[0]
            
            # Atualiza o último comando com os novos dados
            ultimo_comando_enviado = {
                "text": texto_mensagem,
                "icon_name": nome_icone,
                "icon_data": ICONS.get(nome_icone, ICONS["off"])
            }
            
            print(f"Novo comando recebido e guardado: {ultimo_comando_enviado}")

            # Redireciona o navegador de volta para a página principal
            self.send_response(303)
            self.send_header('Location', '/')
            self.end_headers()

    def get_html_content(self):
        # Função que gera o HTML da página web
        return f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Painel de Notificacoes</title>
            <meta name="viewport" content="width=device-width, initial-scale=1">
            <style>
                body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #f0f2f5; color: #1c1e21; display: flex; justify-content: center; align-items: center; height: 100vh; margin: 0; }}
                .container {{ background: white; padding: 30px; border-radius: 12px; box-shadow: 0 4px 12px rgba(0,0,0,0.15); width: 90%; max-width: 500px; text-align: center; }}
                h1 {{ color: #333; margin-bottom: 25px; }}
                form {{ display: flex; flex-direction: column; gap: 20px; }}
                textarea {{ font-size: 16px; padding: 12px; border: 1px solid #dddfe2; border-radius: 8px; resize: vertical; min-height: 80px; }}
                .icon-selector {{ display: flex; justify-content: center; gap: 15px; flex-wrap: wrap; }}
                .icon-selector label {{ display: flex; flex-direction: column; align-items: center; cursor: pointer; }}
                .icon-selector input[type="radio"] {{ display: none; }}
                .icon-selector .icon-box {{ font-size: 32px; padding: 15px; border-radius: 8px; border: 2px solid #ccd0d5; transition: all 0.2s; }}
                .icon-selector input:checked + .icon-box {{ background-color: #e7f3ff; border-color: #1877f2; color: #1877f2; }}
                button {{ background-color: #1877f2; color: white; font-size: 18px; font-weight: bold; border: none; padding: 15px; border-radius: 8px; cursor: pointer; transition: background-color 0.2s; }}
                button:hover {{ background-color: #166fe5; }}
            </style>
        </head>
        <body>
            <div class="container">
                <h1>Painel de Notificacoes</h1>
                <form action="/send_notification" method="post">
                    <textarea name="message" placeholder="Escreva a sua mensagem aqui...">{ultimo_comando_enviado['text']}</textarea>
                    <div class="icon-selector">
                        <label title="Coração"><input type="radio" name="icon" value="coracao" {'checked' if ultimo_comando_enviado['icon_name'] == 'coracao' else ''}><span class="icon-box">coracao</span></label>
                        <label title="Sorriso"><input type="radio" name="icon" value="sorriso" {'checked' if ultimo_comando_enviado['icon_name'] == 'sorriso' else ''}><span class="icon-box">sorisso</span></label>
                        <label title="Seta"><input type="radio" name="icon" value="seta" {'checked' if ultimo_comando_enviado['icon_name'] == 'seta' else ''}><span class="icon-box"></span>seta</label>
                        <label title="Apagar"><input type="radio" name="icon" value="off" {'checked' if ultimo_comando_enviado['icon_name'] == 'off' else ''}><span class="icon-box"></span>desligado</label>
                    </div>
                    <button type="submit">Enviar para a Placa</button>
                </form>
            </div>
        </body>
        </html>
        """

# --- INICIAR O SERVIDOR ---
with socketserver.TCPServer(("", PORT), NotificationHandler) as httpd:
    ip = get_local_ip() # Usa a nossa nova função robusta
    print("Servidor do Painel de Notificacoes iniciado!")
    print(f"Aceda ao painel no seu navegador em: http://{ip}:{PORT}")
    print(f"A sua placa vai usar este mesmo IP para obter os comandos.")
    httpd.serve_forever()
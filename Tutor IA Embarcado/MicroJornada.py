import cv2
import mediapipe as mp

# Inicializa a captura de vídeo da câmera padrão (índice 0)
cap = cv2.VideoCapture(0)
if not cap.isOpened():
    print("Erro: Não foi possível abrir a câmera.")
    exit()

# Inicializa o detector de mãos do MediaPipe
mp_hands = mp.solutions.hands
# Configura o detector para uma mão com alta confiança na detecção
hands = mp_hands.Hands(max_num_hands=1, min_detection_confidence=0.7)
# Utilitário para desenhar os pontos e conexões da mão
mp_draw = mp.solutions.drawing_utils

print("Iniciando detecção de mão... Pressione 'q' para sair.")

# Loop principal para processar cada quadro do vídeo
while True:
    # Lê um quadro da câmera
    success, img = cap.read()
    if not success:
        print("Ignorando quadro vazio da câmera.")
        continue

    # Inverte a imagem horizontalmente (efeito de espelho) para uma visualização mais intuitiva
    img = cv2.flip(img, 1)
    
    # Converte a imagem de BGR (padrão OpenCV) para RGB (padrão MediaPipe)
    img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    
    # Processa a imagem para detectar mãos
    results = hands.process(img_rgb)

    # Verifica se alguma mão foi detectada
    if results.multi_hand_landmarks:
        # Itera sobre cada mão detectada (neste caso, no máximo uma)
        for hand_landmarks in results.multi_hand_landmarks:
            # Desenha os pontos de referência e as conexões na imagem original
            mp_draw.draw_landmarks(img, hand_landmarks, mp_hands.HAND_CONNECTIONS)
        print("Mão detectada!")
    else:
        # Nenhuma mão foi detectada no quadro
        print("Nenhuma mão...")

    # Exibe a imagem processada em uma janela
    cv2.imshow("Detector de Mão", img)
    
    # Espera pela tecla 'q' para encerrar o programa
    if cv2.waitKey(5) & 0xFF == ord('q'):
        break

# Libera os recursos ao finalizar
print("Finalizando...")
cap.release()
cv2.destroyAllWindows()
# 🤖 Tutor IA Embarcado | Raspberry Pi Pico W & Gemini API

Projeto de hardware de baixo custo focado em educação (Metodologia STEAM), desenvolvido como parte das minhas validações práticas de Iniciação Científica. 

Este sistema transforma uma **Raspberry Pi Pico W** em um tutor interativo e acessível. O usuário escolhe um tema de estudo, e o microcontrolador se comunica com a **API do Gemini** para gerar um quiz dinâmico e personalizado. A interação acontece inteiramente no hardware físico, utilizando componentes de baixíssimo custo.

## 🚀 Arquitetura e Impacto
* **Integração Edge-to-Cloud:** Conexão direta do microcontrolador via Wi-Fi com LLMs (Gemini Flash 1.5) e processamento de requisições web.
* **Acessibilidade e Baixo Custo:** Arquitetura pensada para democratizar o ensino tecnológico, exigindo apenas a placa Pico W, um display simples e dois botões de navegação.
* **Dinâmica STEAM:** Sistema agnóstico de conteúdo, permitindo a geração de material de estudo e desafios sobre *qualquer* disciplina sob demanda.

## 🛠️ Stack Tecnológica e Hardware
* **Linguagem:** MicroPython / Python
* **Hardware:** Raspberry Pi Pico W
* **Periféricos:** Display e Push Buttons (GPIO)
* **Inteligência Artificial:** Google Gemini API
* **Comunicação:** HTTP Requests / Servidor Ponte

## 🧠 Lógica de Funcionamento
O sistema capta o input do usuário através do hardware, formata um prompt específico para a API de IA solicitando um formato de quiz, recebe a resposta em JSON/Texto estruturado, processa esses dados na memória limitada da placa e exibe as perguntas e alternativas na tela, validando as respostas do usuário em tempo real através dos botões físicos.

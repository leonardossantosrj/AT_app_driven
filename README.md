# Análise de Partidas de Futebol com LLM

Aplicação que analisa partidas de futebol usando os dados abertos da
[StatsBomb](https://github.com/statsbomb/open-data) e um modelo de linguagem (Google Gemini).

## Objetivo

Transformar os eventos de uma partida em informação fácil de entender:

- **Sumarização**: um resumo em texto do que aconteceu no jogo.
- **Perfil de jogador**: estatísticas de um jogador na partida (passes, finalizações, desarmes, minutos, etc).
- **Narração personalizada**: narração da partida nos estilos formal, humorístico ou técnico.

O projeto tem duas versões independentes, que cobrem as mesmas funcionalidades:

1. **FastAPI + LLM**: uma API com endpoints para sumário, perfil e narração.
2. **Streamlit + LangChain**: uma interface interativa com um agente ReAct que responde perguntas sobre a partida.

## Estrutura

```
app/
├── core/            # lógica compartilhada (dados, eventos, perfil, LLM)
├── api/             # versão FastAPI
└── streamlit_app/   # versão Streamlit + agente ReAct
docs/                # prints e exemplos
requirements.txt
.env.example
```

## Como configurar

Requer Python 3.8 ou superior.

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # depois coloque sua GOOGLE_API_KEY no .env
```

A chave do Gemini pode ser criada gratuitamente no [Google AI Studio](https://aistudio.google.com/apikey).

## Como executar

Buscar os dados brutos de uma partida (padrão: final da Copa 2022, Argentina x França, ID `3869685`):

```bash
python -m app.core.dados
```

Saída:

```
Partida 3869685: 4407 eventos
Times: France, Argentina
Primeiro evento: Starting XI - Argentina
```

_As instruções da API e do Streamlit serão adicionadas nas próximas etapas._

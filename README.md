# Análise de Partidas de Futebol com LLM

Aplicação que analisa partidas de futebol usando os dados abertos da
[StatsBomb](https://github.com/statsbomb/open-data) e um modelo de linguagem (Google Gemini).

## Objetivo

Transformar os eventos de uma partida em informação fácil de entender:

- **Sumarização**: um resumo em texto do que aconteceu no jogo.
- **Perfil de jogador**: estatísticas de um jogador na partida (passes, finalizações, desarmes, minutos, etc).
- **Narração personalizada**: narração da partida nos estilos formal, humorístico ou técnico.

O projeto tem duas versões independentes, que cobrem as mesmas funcionalidades:

1. **FastAPI + LLM**: uma API com endpoints para sumário, perfil, comparação de jogadores, eventos filtrados e narração.
2. **Streamlit + LangChain**: uma interface interativa com filtros, gráficos e um agente ReAct que responde perguntas sobre a partida.

As duas versões rodam separadas (uma não depende da outra) e usam a mesma lógica de `app/core`, então dão sempre os mesmos números.

| Funcionalidade | FastAPI | Streamlit |
|---|---|---|
| Seleção da partida por ID | `match_id` em todos os endpoints | barra lateral |
| Eventos principais e filtros | `/match_summary`, `/match_events` | aba Eventos |
| Sumarização com LLM | `/match_summary` | aba Resumo e narração |
| Narração (formal, humorístico, técnico) | `/match_narration` | aba Resumo e narração |
| Perfil de jogador | `/player_profile` | aba Perfil de jogador |
| Comparação entre dois jogadores | `/compare_players` | aba Comparação |
| Estatísticas e gráficos | — | aba Estatísticas |
| Perguntas em linguagem natural (agente ReAct) | — | aba Pergunte ao agente |

![Interface Streamlit](docs/img/01_eventos.png)

## Estrutura

```
app/
├── core/                  # lógica compartilhada (sem web)
│   ├── dados.py           # StatsBombPy: buscar a partida (dados brutos)
│   ├── eventos.py         # placar, gols, assistências, cartões e filtro de eventos
│   ├── perfil.py          # perfil de jogador
│   ├── estatisticas.py    # tabela de estatísticas de todos os jogadores
│   └── llm.py             # Gemini: sumarização e narração
├── api/                   # versão 1: FastAPI
│   ├── main.py            # endpoints
│   └── schemas.py         # modelos Pydantic (entrada e saída)
└── streamlit_app/         # versão 2: Streamlit + LangChain
    ├── main.py            # interface
    ├── agente.py          # agente ReAct
    └── ferramentas.py     # ferramentas (tools) do agente
docs/
└── img/                   # prints da interface e da API
requirements.txt
.env.example
```

## Como configurar

Requer Python 3.11 ou superior (testado com Python 3.13).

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

Eventos principais (placar, gols, assistências, cartões, substituições) em JSON:

```bash
python -m app.core.eventos
```

Sumarização da partida com o Gemini:

```bash
python -m app.core.llm
```

Exemplo de saída:

> Em um grande duelo, a Argentina venceu a França nos pênaltis por 4 a 2, após um empate por 3 a 3 no tempo regulamentar e na prorrogação. Os gols argentinos foram marcados por Messi, duas vezes (sendo um de pênalti), e por Di María, após assistência de Mac Allister. A seleção francesa respondeu com três gols de Mbappé, que converteu dois pênaltis e marcou outro a partir de um passe de Thuram. (...)

O modelo padrão é o `gemini-3.5-flash`; para trocar, defina `GEMINI_MODEL` no `.env`.

Perfil de um jogador (aceita nome completo, apelido ou parte do nome, com ou sem acento):

```bash
python -m app.core.perfil
```

Exemplo de saída (resumido) para `perfil_jogador(3869685, "Messi")`:

```json
{
  "apelido": "Lionel Messi",
  "time": "Argentina",
  "posicao": "Right Wing",
  "minutos_jogados": 124,
  "passes": {"total": 60, "certos": 49, "precisao_pct": 81.7, "assistencias": 0},
  "finalizacoes": {"total": 5, "no_alvo": 4, "gols": 2, "xg": 1.46},
  "defesa": {"desarmes": 2, "desarmes_certos": 1, "interceptacoes": 0},
  "cartoes": []
}
```

Narração personalizada (estilos: `formal`, `humoristico`, `tecnico`):

```bash
python -m app.core.llm humoristico
```

Trechos de saída para a final da Copa 2022:

- **Formal**: "Aos 22 minutos, a Argentina abriu o placar em cobrança de pênalti convertida por Messi. Mantendo o controle das ações, a equipe ampliou a vantagem aos 35 minutos com gol de Di María, após assistência de Mac Allister."
- **Humorístico**: "Messi foi pra cobrança na calma de quem toma água de coco na praia e mandou pro fundo da rede: 1 a 0!"
- **Técnico**: "Mbappé comandou o momento de virada do jogo: reduziu de pênalti aos 79 minutos (xG 0.78) e, apenas um minuto depois, empatou a partida ao aproveitar passe de Thuram em uma finalização de menor probabilidade (xG 0.10)."

## API (FastAPI)

```bash
uvicorn app.api.main:app --reload
```

Documentação interativa (dá para testar pelo navegador): http://127.0.0.1:8000/docs

| Endpoint | Método | Entrada (JSON) | Saída |
|---|---|---|---|
| `/match_summary` | POST | `{"match_id": 3869685}` | placar, gols, cartões, substituições e `resumo` gerado pelo LLM |
| `/player_profile` | POST | `{"match_id": 3869685, "jogador": "Messi"}` | perfil do jogador (mesmo formato do exemplo acima) |
| `/match_narration` | POST | `{"match_id": 3869685, "estilo": "humoristico"}` | narração no estilo `formal`, `humoristico` ou `tecnico` |
| `/players` | POST | `{"match_id": 3869685}` | jogadores da partida (nome, apelido, time, número) |
| `/match_events` | POST | `{"match_id": 3869685, "tipos": ["gol", "cartao"], "tempo": 2}` | eventos filtrados por tipo, jogador, time e tempo |
| `/compare_players` | POST | `{"match_id": 3869685, "jogador_1": "Messi", "jogador_2": "Mbappé"}` | os dois perfis e quem foi melhor em cada estatística |

Entradas e saídas são validadas com Pydantic ([app/api/schemas.py](app/api/schemas.py)).
Erros: `404` para partida ou jogador não encontrado, `422` para entrada inválida, `502` se o LLM falhar.

![Documentação da API](docs/img/08_api_docs.png)

Exemplo com `curl`:

```bash
curl -X POST http://127.0.0.1:8000/player_profile \
  -H "Content-Type: application/json" \
  -d '{"match_id": 3869685, "jogador": "Mbappe"}'
```

## Interface (Streamlit)

```bash
streamlit run app/streamlit_app/main.py
```

Abre em http://localhost:8501. Na barra lateral, escolha uma partida de exemplo ou digite o ID da StatsBomb.

A interface tem seis abas:

| Aba | O que tem |
|---|---|
|**Eventos** | filtros por tipo de evento (gols, cartões, finalizações, assistências, substituições, faltas, desarmes, dribles, interceptações, impedimentos), time, tempo e jogador; contagem por tipo, linha do tempo e tabela |
|**Estatísticas** | gráfico de barras dos jogadores na estatística escolhida (com filtro por tempo e time), comparação entre os times e tabela interativa ordenável, com download em CSV |
|**Perfil de jogador** | números principais e a tabela completa de estatísticas do jogador |
|**Comparação** | dois jogadores lado a lado: gráfico de radar e tabela com quem foi melhor em cada estatística |
|**Resumo e narração** | botões que chamam o Gemini para gerar o resumo e a narração no estilo escolhido |
|**Pergunte ao agente** | chat com um agente ReAct (LangChain) que consulta os dados antes de responder; dá para abrir o raciocínio de cada resposta |

O placar fica no topo, com a disputa de pênaltis quando houver.

### Agente ReAct

O agente ([app/streamlit_app/agente.py](app/streamlit_app/agente.py)) alterna entre *Thought*, *Action* e *Observation* até chegar à resposta, e guarda o histórico da conversa. Ferramentas disponíveis ([app/streamlit_app/ferramentas.py](app/streamlit_app/ferramentas.py)):

| Ferramenta | Para quê | Exemplo de entrada |
|---|---|---|
| `resumo_da_partida` | placar, gols, cartões, substituições | — |
| `consultar_eventos` | eventos específicos com minuto e jogador | `tipo=finalizacao; jogador=Messi; tempo=1` |
| `ranking_estatistica` | quem teve mais de uma estatística | `estatistica=passes; tempo=2` |
| `comparar_jogadores` | dois jogadores lado a lado | `Messi, Mbappé` |
| `perfil_de_jogador` | perfil completo | `Enzo` |

Também dá para testar pelo terminal:

```bash
python -m app.streamlit_app.agente "Qual jogador teve mais finalizações no primeiro tempo?"
```

Se o modelo principal estiver sobrecarregado (erro 503 do Google), o sistema passa automaticamente para os modelos reserva (`gemini-3.5-flash-lite` e depois `gemini-3.1-flash-lite`). Foi necessário colocar esse ponto porque nos testes, não estava rolando a resposta por conta de sobrecarga.

## Fluxo completo

1. **Escolher a partida**: pelo ID da StatsBomb (na API, campo `match_id`; no Streamlit, barra lateral).
2. **Ver os eventos**: placar, gols, cartões, e filtros por tipo, time, tempo e jogador.
3. **Gerar resumo e narração**: o Gemini escreve o resumo e a narração no estilo escolhido.
4. **Analisar jogadores**: perfil detalhado, rankings, gráficos e comparação entre dois jogadores.
5. **Perguntar ao agente** (Streamlit): "Quem deu mais passes na partida?", "Qual jogador teve mais finalizações no primeiro tempo?".

Testado com as finais da Copa 2022 (`3869685`), da Euro 2024 (`3943043`) e da Copa 2018 (`8658`).

## Prints

| | |
|---|---|
| ![Eventos](docs/img/01_eventos.png) Eventos com filtros e linha do tempo | ![Estatísticas](docs/img/02_estatisticas.png) Gráfico de estatísticas por jogador |
| ![Times](docs/img/03_estatisticas_times.png) Times lado a lado e tabela interativa | ![Perfil](docs/img/04_perfil.png) Perfil de jogador |
| ![Comparação](docs/img/05_comparacao.png) Comparação entre dois jogadores | ![Resumo e narração](docs/img/06_resumo_narracao.png) Resumo e narração humorística |
| ![Agente](docs/img/07_agente.png) Agente ReAct e seu raciocínio | ![API](docs/img/09_api_player_profile.png) API: `/player_profile` pelo Swagger |

## Tecnologias

- [StatsBombPy](https://github.com/statsbomb/statsbombpy) — dados abertos de partidas
- [Google Gemini](https://ai.google.dev/) via [LangChain](https://python.langchain.com/) — sumarização, narração e agente ReAct
- [FastAPI](https://fastapi.tiangolo.com/) e [Pydantic](https://docs.pydantic.dev/) — API
- [Streamlit](https://streamlit.io/) e [Plotly](https://plotly.com/python/) — interface e gráficos

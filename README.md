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

Entradas e saídas são validadas com Pydantic ([app/api/schemas.py](app/api/schemas.py)).
Erros: `404` para partida ou jogador não encontrado, `422` para entrada inválida, `502` se o LLM falhar.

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


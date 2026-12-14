"""Interface Streamlit para análise de partidas.

Para rodar:  streamlit run app/streamlit_app/main.py
"""

import sys
from pathlib import Path

# Garante que a raiz do projeto esteja no path para importar app.core
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from requests.exceptions import HTTPError

from app.core.dados import PARTIDA_PADRAO, carregar_eventos
from app.core.estatisticas import COLUNAS, estatisticas_jogadores
from app.core.eventos import PERIODOS, TIPOS_EVENTO, extrair_eventos_principais, filtrar_eventos
from app.core.llm import ESTILOS, narrar_partida, resumir_partida
from app.core.perfil import listar_jogadores, perfil_jogador
from app.streamlit_app.agente import criar_agente

PARTIDAS_EXEMPLO = {
    "Final Copa 2022 - Argentina x França": 3869685,
    "Final Euro 2024 - Espanha x Inglaterra": 3943043,
    "Final Copa 2018 - França x Croácia": 8658,
}
NOMES_ESTILO = {"formal": "Formal", "humoristico": "Humorístico", "tecnico": "Técnico"}
CARTOES = {"Yellow Card": "🟨 Amarelo", "Second Yellow": "🟨🟥 Segundo amarelo", "Red Card": "🟥 Vermelho"}
TODOS = "Todos"
# Estatísticas usadas no radar da comparação (todas "quanto mais, melhor")
RADAR = ["passes_certos", "finalizacoes", "gols", "xg", "assistencias", "desarmes_certos",
         "interceptacoes", "recuperacoes", "dribles_certos", "faltas_sofridas"]

st.set_page_config(page_title="Análise de Partidas", page_icon="⚽", layout="wide")
st.title("⚽ Análise de Partidas de Futebol")

# ---------- Seleção da partida ----------
with st.sidebar:
    st.header("Partida")
    exemplo = st.selectbox("Exemplos", list(PARTIDAS_EXEMPLO))
    match_id = st.number_input(
        "ID da partida (StatsBomb)", min_value=1, step=1, value=PARTIDAS_EXEMPLO.get(exemplo, PARTIDA_PADRAO)
    )
    match_id = int(match_id)
    st.caption("Os IDs estão em github.com/statsbomb/open-data")

try:
    with st.spinner("Carregando dados da partida..."):
        eventos = extrair_eventos_principais(match_id)
except HTTPError:
    st.error(f"Partida {match_id} não encontrada na StatsBomb.")
    st.stop()

time_a, time_b = eventos["times"]
CORES = {time_a: "#4C78A8", time_b: "#E45756"}
jogadores = [j for j in listar_jogadores(match_id) if j["jogou"]]
apelidos = {j["nome"]: j["apelido"] for j in jogadores}
periodos_jogo = sorted(int(p) for p in carregar_eventos(match_id)["period"].unique() if p in PERIODOS)


def rotulo_jogador(j):
    return f"{j['apelido']} ({j['time']}, nº {j['numero']})"


def rotulo_tempo(p):
    return p if p == TODOS else PERIODOS[p]


# ---------- Placar ----------
col_a, col_placar, col_b = st.columns([2, 1, 2])
col_a.markdown(f"<h2 style='text-align:right'>{time_a}</h2>", unsafe_allow_html=True)
col_placar.markdown(
    f"<h1 style='text-align:center'>{eventos['placar'][time_a]} x {eventos['placar'][time_b]}</h1>",
    unsafe_allow_html=True,
)
col_b.markdown(f"<h2>{time_b}</h2>", unsafe_allow_html=True)
if eventos["penaltis"]:
    p = eventos["penaltis"]
    col_placar.markdown(f"<p style='text-align:center'>Pênaltis: {p[time_a]} x {p[time_b]}</p>", unsafe_allow_html=True)

aba_eventos, aba_estat, aba_perfil, aba_comp, aba_texto, aba_agente = st.tabs([
    "📋 Eventos", "📊 Estatísticas", "👤 Perfil de jogador", "⚖️ Comparação",
    "📝 Resumo e narração", "🤖 Pergunte ao agente",
])

# ---------- Eventos (com filtros) ----------
with aba_eventos:
    st.subheader("Explorar eventos")
    f1, f2, f3, f4 = st.columns([3, 1, 1, 2])
    tipos = f1.multiselect(
        "Tipos de evento", list(TIPOS_EVENTO), default=["gol", "cartao"],
        format_func=lambda t: TIPOS_EVENTO[t][0], key="ev_tipos",
    )
    filtro_time = f2.selectbox("Time", [TODOS, time_a, time_b], key="ev_time")
    filtro_tempo = f3.selectbox("Tempo", [TODOS] + periodos_jogo, format_func=rotulo_tempo, key="ev_tempo")
    filtro_jogador = f4.selectbox("Jogador", [TODOS] + jogadores, key="ev_jogador",
                                  format_func=lambda j: j if j == TODOS else rotulo_jogador(j))

    if not tipos:
        st.info("Escolha pelo menos um tipo de evento.")
    else:
        tabela_ev = filtrar_eventos(
            match_id, tipos,
            jogador=None if filtro_jogador == TODOS else filtro_jogador["nome"],
            time=None if filtro_time == TODOS else filtro_time,
            periodo=None if filtro_tempo == TODOS else filtro_tempo,
        )
        tabela_ev["jogador"] = tabela_ev["jogador"].map(lambda n: apelidos.get(n, n))

        contagem = tabela_ev["tipo"].value_counts()
        for coluna, tipo in zip(st.columns(len(tipos)), tipos):
            nome = TIPOS_EVENTO[tipo][0]
            coluna.metric(nome, int(contagem.get(nome, 0)))

        if tabela_ev.empty:
            st.info("Nenhum evento com esses filtros.")
        else:
            linha_tempo = px.scatter(
                tabela_ev, x="minuto", y="time", color="tipo", symbol="tipo",
                hover_data=["jogador", "detalhe", "tempo"], title="Linha do tempo",
            )
            linha_tempo.update_traces(marker_size=13)
            linha_tempo.update_layout(height=260, yaxis_title=None, xaxis_title="Minuto", legend_title=None)
            st.plotly_chart(linha_tempo, width="stretch")
            st.dataframe(tabela_ev.rename(columns=str.capitalize), hide_index=True, width="stretch")

# ---------- Estatísticas (gráficos e tabela interativa) ----------
with aba_estat:
    e1, e2, e3, e4 = st.columns([2, 1, 1, 1])
    estat = e1.selectbox("Estatística", list(COLUNAS), format_func=COLUNAS.get, key="es_estat")
    tempo_estat = e2.selectbox("Tempo", [TODOS] + periodos_jogo, format_func=rotulo_tempo, key="es_tempo")
    time_estat = e3.selectbox("Time", [TODOS, time_a, time_b], key="es_time")
    quantidade = e4.slider("Jogadores", 5, 20, 10, key="es_qtd")

    tabela = estatisticas_jogadores(match_id, None if tempo_estat == TODOS else tempo_estat)
    if time_estat != TODOS:
        tabela = tabela[tabela["time"] == time_estat]

    top = tabela.nlargest(quantidade, estat)
    grafico = px.bar(
        top, x=estat, y="jogador", color="time", orientation="h", color_discrete_map=CORES, text=estat,
        title=f"{COLUNAS[estat]} por jogador" + ("" if tempo_estat == TODOS else f" ({PERIODOS[tempo_estat]})"),
    )
    grafico.update_layout(height=max(300, 32 * len(top)), yaxis_title=None, xaxis_title=COLUNAS[estat],
                          legend_title=None, yaxis={"categoryorder": "total ascending"})
    st.plotly_chart(grafico, width="stretch")

    st.subheader("Times lado a lado")
    st.caption("Cada barra mostra a divisão da estatística entre os dois times; o número é o valor real.")
    totais = estatisticas_jogadores(match_id).groupby("time")[
        ["passes", "passes_certos", "finalizacoes", "finalizacoes_no_alvo", "xg", "desarmes_certos",
         "interceptacoes", "recuperacoes", "dribles_certos", "faltas_cometidas"]
    ].sum().T.rename(index=COLUNAS).reset_index(names="estatistica")
    totais = totais.melt(id_vars="estatistica", var_name="time", value_name="valor")
    totais["valor"] = totais["valor"].round(2)
    totais["percentual"] = 100 * totais["valor"] / totais.groupby("estatistica")["valor"].transform("sum").replace(0, 1)
    grafico_times = px.bar(totais, x="percentual", y="estatistica", color="time", orientation="h",
                           color_discrete_map=CORES, text="valor", hover_data={"percentual": ":.0f"})
    grafico_times.update_layout(height=440, yaxis_title=None, xaxis_title="% do total da partida",
                                legend_title=None, barmode="stack", xaxis_range=[0, 100])
    st.plotly_chart(grafico_times, width="stretch")

    st.subheader("Tabela completa")
    st.caption("Clique no nome de uma coluna para ordenar.")
    st.dataframe(
        tabela.rename(columns={"jogador": "Jogador", "time": "Time", **COLUNAS}),
        hide_index=True, width="stretch",
        column_config={"xG": st.column_config.NumberColumn(format="%.2f")},
    )
    st.download_button("Baixar tabela (CSV)", tabela.to_csv(index=False).encode("utf-8"),
                       file_name=f"estatisticas_{match_id}.csv", mime="text/csv")

# ---------- Perfil de jogador ----------
with aba_perfil:
    escolhido = st.selectbox("Jogador", jogadores, format_func=rotulo_jogador, key="pf_jogador")
    perfil = perfil_jogador(match_id, escolhido["nome"])

    st.markdown(
        f"### {perfil['apelido']}\n"
        f"{perfil['time']} · nº {perfil['numero']} · {perfil['posicao']} · "
        f"{'Titular' if perfil['titular'] else 'Reserva'}"
        + (f" · {', '.join(CARTOES.get(c, c) for c in perfil['cartoes'])}" if perfil["cartoes"] else "")
    )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Minutos jogados", perfil["minutos_jogados"])
    c2.metric("Gols", perfil["finalizacoes"]["gols"])
    c3.metric("Assistências", perfil["passes"]["assistencias"])
    c4.metric("Precisão de passe", f"{perfil['passes']['precisao_pct']}%")

    st.dataframe(
        pd.DataFrame([
            ("Passes", "Total", perfil["passes"]["total"]),
            ("Passes", "Certos", perfil["passes"]["certos"]),
            ("Passes", "Passes para finalização", perfil["passes"]["passes_para_finalizacao"]),
            ("Finalizações", "Total", perfil["finalizacoes"]["total"]),
            ("Finalizações", "No alvo", perfil["finalizacoes"]["no_alvo"]),
            ("Finalizações", "xG", perfil["finalizacoes"]["xg"]),
            ("Defesa", "Desarmes", perfil["defesa"]["desarmes"]),
            ("Defesa", "Desarmes certos", perfil["defesa"]["desarmes_certos"]),
            ("Defesa", "Interceptações", perfil["defesa"]["interceptacoes"]),
            ("Defesa", "Recuperações", perfil["defesa"]["recuperacoes"]),
            ("Dribles", "Total", perfil["dribles"]["total"]),
            ("Dribles", "Certos", perfil["dribles"]["certos"]),
            ("Faltas", "Cometidas", perfil["faltas"]["cometidas"]),
            ("Faltas", "Sofridas", perfil["faltas"]["sofridas"]),
        ], columns=["Categoria", "Estatística", "Valor"]).assign(Valor=lambda t: t["Valor"].map("{:g}".format)),
        hide_index=True, width="stretch",
    )

# ---------- Comparação entre dois jogadores ----------
with aba_comp:
    # Começa comparando o jogador de maior xG de cada time
    xg = estatisticas_jogadores(match_id).set_index("jogador")["xg"]
    indice_a, indice_b = (
        max((i for i, j in enumerate(jogadores) if j["time"] == t), key=lambda i: xg[jogadores[i]["apelido"]])
        for t in (time_a, time_b)
    )
    s1, s2 = st.columns(2)
    jog_1 = s1.selectbox("Jogador 1", jogadores, index=indice_a, format_func=rotulo_jogador, key="cp_1")
    jog_2 = s2.selectbox("Jogador 2", jogadores, index=indice_b, format_func=rotulo_jogador, key="cp_2")

    if jog_1["nome"] == jog_2["nome"]:
        st.warning("Escolha dois jogadores diferentes.")
    else:
        todos = estatisticas_jogadores(match_id).set_index("jogador")
        a, b = jog_1["apelido"], jog_2["apelido"]
        perfil_a, perfil_b = perfil_jogador(match_id, jog_1["nome"]), perfil_jogador(match_id, jog_2["nome"])

        m1, m2 = st.columns(2)
        m1.metric(f"Minutos - {a}", perfil_a["minutos_jogados"])
        m2.metric(f"Minutos - {b}", perfil_b["minutos_jogados"])

        # Radar: cada estatística vira % do maior valor da partida, para caber na mesma escala
        maximos = todos[RADAR].max().replace(0, 1)
        rotulos = [COLUNAS[c] for c in RADAR]
        radar = go.Figure()
        for nome, cor in [(a, "#4C78A8"), (b, "#E45756")]:
            valores = (100 * todos.loc[nome, RADAR] / maximos).round(0).tolist()
            brutos = [todos.loc[nome, c] for c in RADAR]
            radar.add_trace(go.Scatterpolar(
                r=valores + valores[:1], theta=rotulos + rotulos[:1], fill="toself", name=nome,
                line_color=cor, customdata=brutos + brutos[:1],
                hovertemplate="%{theta}: %{customdata} (%{r}% do maior da partida)<extra>" + nome + "</extra>",
            ))
        radar.update_layout(polar={"radialaxis": {"range": [0, 100], "ticksuffix": "%"}}, height=480,
                            title="Comparação (% do melhor valor da partida em cada estatística)")
        st.plotly_chart(radar, width="stretch")

        comparacao = pd.DataFrame({
            "Estatística": list(COLUNAS.values()),
            a: [todos.loc[a, c] for c in COLUNAS],
            b: [todos.loc[b, c] for c in COLUNAS],
        })
        comparacao["Melhor"] = comparacao.apply(
            lambda linha: "Empate" if linha[a] == linha[b] else (a if linha[a] > linha[b] else b), axis=1
        )
        comparacao.loc[comparacao["Estatística"] == "Faltas cometidas", "Melhor"] = "-"
        for nome in (a, b):
            comparacao[nome] = comparacao[nome].map("{:g}".format)
        st.dataframe(comparacao, hide_index=True, width="stretch")

# ---------- Resumo e narração (LLM) ----------
with aba_texto:
    if st.button("Gerar resumo da partida"):
        with st.spinner("O Gemini está escrevendo o resumo..."):
            st.session_state[f"resumo_{match_id}"] = resumir_partida(match_id)
    if f"resumo_{match_id}" in st.session_state:
        st.success(st.session_state[f"resumo_{match_id}"])

    st.divider()
    estilo = st.radio("Estilo da narração", list(ESTILOS), format_func=NOMES_ESTILO.get, horizontal=True)
    if st.button("Gerar narração"):
        with st.spinner("Narrando a partida..."):
            st.session_state[f"narracao_{match_id}_{estilo}"] = narrar_partida(match_id, estilo)
    if f"narracao_{match_id}_{estilo}" in st.session_state:
        st.markdown(st.session_state[f"narracao_{match_id}_{estilo}"])

# ---------- Agente ReAct ----------
with aba_agente:
    st.caption(
        "O agente usa ferramentas para consultar os dados da partida antes de responder. "
        "Exemplos: *Quem deu mais passes na partida?* · *Qual jogador teve mais finalizações no primeiro tempo?* "
        "· *Compare Messi e Mbappé* · *Quais cartões a França recebeu?*"
    )
    chave_agente, chave_msgs = f"agente_{match_id}", f"mensagens_{match_id}"
    if chave_agente not in st.session_state:
        st.session_state[chave_agente] = criar_agente(match_id)
        st.session_state[chave_msgs] = []

    conversa = st.container()
    for msg in st.session_state[chave_msgs]:
        with conversa.chat_message(msg["papel"]):
            st.markdown(msg["texto"])
            if msg.get("passos"):
                with st.expander("Ver raciocínio do agente (ReAct)"):
                    for acao, observacao in msg["passos"]:
                        st.markdown(f"**Ação:** `{acao.tool}` · **Entrada:** `{acao.tool_input}`")
                        st.code(str(observacao), language=None)

    pergunta = st.chat_input("Pergunte algo sobre a partida")
    if pergunta:
        st.session_state[chave_msgs].append({"papel": "user", "texto": pergunta})
        with conversa.chat_message("user"):
            st.markdown(pergunta)
        with conversa.chat_message("assistant"):
            with st.spinner("Consultando os dados..."):
                try:
                    resultado = st.session_state[chave_agente].invoke({"input": pergunta})
                    resposta = resultado["output"]
                    # "_Exception" é o passo interno em que o modelo errou o formato e se corrigiu
                    passos = [(a, o) for a, o in resultado["intermediate_steps"] if a.tool != "_Exception"]
                except Exception as erro:
                    resposta, passos = f"Não consegui responder agora (erro no LLM: {erro}). Tente de novo.", []
        st.session_state[chave_msgs].append({"papel": "assistant", "texto": resposta, "passos": passos})
        st.rerun()

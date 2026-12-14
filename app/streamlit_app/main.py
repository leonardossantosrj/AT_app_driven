"""Interface Streamlit para análise de partidas.

Para rodar:  streamlit run app/streamlit_app/main.py
"""

import sys
from pathlib import Path

# Garante que a raiz do projeto esteja no path para importar app.core
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd
import streamlit as st
from requests.exceptions import HTTPError

from app.core.dados import PARTIDA_PADRAO
from app.core.eventos import extrair_eventos_principais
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

st.set_page_config(page_title="Análise de Partidas", page_icon="⚽", layout="wide")
st.title("⚽ Análise de Partidas de Futebol")

# ---------- Seleção da partida ----------
with st.sidebar:
    st.header("Partida")
    exemplo = st.selectbox("Exemplos", list(PARTIDAS_EXEMPLO))
    match_id = st.number_input(
        "ID da partida (StatsBomb)", min_value=1, step=1, value=PARTIDAS_EXEMPLO.get(exemplo, PARTIDA_PADRAO)
    )
    st.caption("Os IDs estão em github.com/statsbomb/open-data")

try:
    with st.spinner("Carregando dados da partida..."):
        eventos = extrair_eventos_principais(int(match_id))
except HTTPError:
    st.error(f"Partida {match_id} não encontrada na StatsBomb.")
    st.stop()

# ---------- Placar ----------
time_a, time_b = eventos["times"]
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

aba_eventos, aba_texto, aba_perfil, aba_agente = st.tabs(
    ["📋 Eventos principais", "📝 Resumo e narração", "👤 Perfil de jogador", "🤖 Pergunte ao agente"]
)

# ---------- Eventos principais ----------
with aba_eventos:
    st.subheader("⚽ Gols")
    if eventos["gols"]:
        gols = pd.DataFrame(eventos["gols"])
        gols["detalhe"] = gols.apply(
            lambda g: "Pênalti" if g["penalti"] else ("Gol contra" if g["contra"] else ""), axis=1
        )
        st.dataframe(
            gols[["minuto", "time", "jogador", "assistencia", "detalhe"]].rename(columns=str.capitalize),
            hide_index=True, width="stretch",
        )
    else:
        st.info("Nenhum gol na partida.")

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Cartões")
        if eventos["cartoes"]:
            cartoes = pd.DataFrame(eventos["cartoes"])
            cartoes["cartao"] = cartoes["cartao"].map(lambda c: CARTOES.get(c, c))
            st.dataframe(cartoes.rename(columns=str.capitalize), hide_index=True, width="stretch")
        else:
            st.info("Nenhum cartão.")
    with col2:
        st.subheader("🔄 Substituições")
        st.dataframe(
            pd.DataFrame(eventos["substituicoes"]).rename(columns=str.capitalize),
            hide_index=True, width="stretch",
        )

# ---------- Resumo e narração (LLM) ----------
with aba_texto:
    if st.button("Gerar resumo da partida"):
        with st.spinner("O Gemini está escrevendo o resumo..."):
            st.session_state[f"resumo_{match_id}"] = resumir_partida(int(match_id))
    if f"resumo_{match_id}" in st.session_state:
        st.success(st.session_state[f"resumo_{match_id}"])

    st.divider()
    estilo = st.radio("Estilo da narração", list(ESTILOS), format_func=NOMES_ESTILO.get, horizontal=True)
    if st.button("Gerar narração"):
        with st.spinner("Narrando a partida..."):
            st.session_state[f"narracao_{match_id}_{estilo}"] = narrar_partida(int(match_id), estilo)
    if f"narracao_{match_id}_{estilo}" in st.session_state:
        st.markdown(st.session_state[f"narracao_{match_id}_{estilo}"])

# ---------- Perfil de jogador ----------
with aba_perfil:
    jogadores = [j for j in listar_jogadores(int(match_id)) if j["jogou"]]
    escolhido = st.selectbox(
        "Jogador", jogadores, format_func=lambda j: f"{j['apelido']} ({j['time']}, nº {j['numero']})"
    )
    perfil = perfil_jogador(int(match_id), escolhido["nome"])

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
        ], columns=["Categoria", "Estatística", "Valor"]).astype({"Valor": str}),
        hide_index=True, width="stretch",
    )

# ---------- Agente ReAct ----------
with aba_agente:
    st.caption(
        "O agente usa ferramentas para consultar os dados da partida antes de responder. "
        "Exemplos: *Quem deu mais passes na partida?* · *Qual jogador teve mais finalizações no primeiro tempo?* "
        "· *Compare Messi e Mbappé* · *Quais cartões a França recebeu?*"
    )
    chave_agente, chave_msgs = f"agente_{match_id}", f"mensagens_{match_id}"
    if chave_agente not in st.session_state:
        st.session_state[chave_agente] = criar_agente(int(match_id))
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
                    resposta, passos = resultado["output"], resultado["intermediate_steps"]
                except Exception as erro:
                    resposta, passos = f"Não consegui responder agora (erro no LLM: {erro}). Tente de novo.", []
        st.session_state[chave_msgs].append({"papel": "assistant", "texto": resposta, "passos": passos})
        st.rerun()

"""API de análise de partidas de futebol (FastAPI + LLM).

Para rodar:  uvicorn app.api.main:app --reload
Documentação interativa: http://127.0.0.1:8000/docs
"""

from fastapi import FastAPI, HTTPException
from requests.exceptions import HTTPError

from app.api.schemas import (
    ComparePlayersRequest,
    ComparePlayersResponse,
    MatchEventsRequest,
    MatchEventsResponse,
    MatchRequest,
    PlayersResponse,
    MatchNarrationRequest,
    MatchNarrationResponse,
    MatchSummaryRequest,
    MatchSummaryResponse,
    PlayerProfileRequest,
    PlayerProfileResponse,
)
from app.core.estatisticas import COLUNAS, estatisticas_jogadores
from app.core.eventos import extrair_eventos_principais, filtrar_eventos
from app.core.llm import narrar_partida, resumir_partida
from app.core.perfil import encontrar_jogador, listar_jogadores, perfil_jogador

app = FastAPI(
    title="Análise de Partidas de Futebol",
    description="Sumarização, perfil e comparação de jogadores, eventos filtrados e narração de partidas "
                "com dados da StatsBomb e Gemini.",
    version="1.0.0",
)


def _partida_nao_encontrada(match_id: int):
    raise HTTPException(status_code=404, detail=f"Partida {match_id} não encontrada na StatsBomb.")


@app.get("/")
def inicio():
    return {"mensagem": "API no ar. Veja a documentação em /docs"}


@app.post("/match_summary", response_model=MatchSummaryResponse)
def match_summary(req: MatchSummaryRequest):
    """Eventos principais da partida e sumarização em texto gerada pelo LLM."""
    try:
        eventos = extrair_eventos_principais(req.match_id)
    except HTTPError:
        _partida_nao_encontrada(req.match_id)

    try:
        resumo = resumir_partida(req.match_id)
    except Exception as erro:
        raise HTTPException(status_code=502, detail=f"Erro ao chamar o LLM: {erro}")

    return {**eventos, "resumo": resumo}


@app.post("/player_profile", response_model=PlayerProfileResponse)
def player_profile(req: PlayerProfileRequest):
    """Perfil detalhado de um jogador na partida."""
    try:
        perfil = perfil_jogador(req.match_id, req.jogador)
    except HTTPError:
        _partida_nao_encontrada(req.match_id)

    if perfil is None:
        raise HTTPException(status_code=404, detail=f"Jogador '{req.jogador}' não encontrado na partida {req.match_id}.")
    return perfil


@app.post("/match_narration", response_model=MatchNarrationResponse)
def match_narration(req: MatchNarrationRequest):
    """Narração da partida no estilo escolhido: formal, humoristico ou tecnico."""
    try:
        extrair_eventos_principais(req.match_id)
    except HTTPError:
        _partida_nao_encontrada(req.match_id)

    try:
        narracao = narrar_partida(req.match_id, req.estilo)
    except Exception as erro:
        raise HTTPException(status_code=502, detail=f"Erro ao chamar o LLM: {erro}")

    return {"match_id": req.match_id, "estilo": req.estilo, "narracao": narracao}


def _jogador_ou_404(match_id: int, nome: str) -> dict:
    jogador = encontrar_jogador(match_id, nome)
    if jogador is None:
        raise HTTPException(status_code=404, detail=f"Jogador '{nome}' não encontrado na partida {match_id}.")
    return jogador


@app.post("/players", response_model=PlayersResponse)
def players(req: MatchRequest):
    """Jogadores relacionados para a partida (use o nome ou apelido nos outros endpoints)."""
    try:
        return {"match_id": req.match_id, "jogadores": listar_jogadores(req.match_id)}
    except HTTPError:
        _partida_nao_encontrada(req.match_id)


@app.post("/match_events", response_model=MatchEventsResponse)
def match_events(req: MatchEventsRequest):
    """Eventos da partida filtrados por tipo, jogador, time e tempo (ex.: só gols e cartões)."""
    try:
        nome = _jogador_ou_404(req.match_id, req.jogador)["nome"] if req.jogador else None
        eventos = filtrar_eventos(req.match_id, req.tipos, nome, req.time, req.tempo)
    except HTTPError:
        _partida_nao_encontrada(req.match_id)
    return {"match_id": req.match_id, "total": len(eventos), "eventos": eventos.to_dict(orient="records")}


@app.post("/compare_players", response_model=ComparePlayersResponse)
def compare_players(req: ComparePlayersRequest):
    """Comparação direta entre dois jogadores da partida."""
    try:
        j1 = _jogador_ou_404(req.match_id, req.jogador_1)
        j2 = _jogador_ou_404(req.match_id, req.jogador_2)
        tabela = estatisticas_jogadores(req.match_id).set_index("jogador")
    except HTTPError:
        _partida_nao_encontrada(req.match_id)
    if j1["nome"] == j2["nome"]:
        raise HTTPException(status_code=422, detail="Escolha dois jogadores diferentes.")

    a, b = j1["apelido"], j2["apelido"]
    comparacao = []
    for coluna, rotulo in COLUNAS.items():
        va, vb = float(tabela.loc[a, coluna]), float(tabela.loc[b, coluna])
        melhor = "Empate" if va == vb else (a if va > vb else b)
        if coluna == "faltas_cometidas":
            melhor = "-"
        comparacao.append({"estatistica": rotulo, "jogador_1": va, "jogador_2": vb, "melhor": melhor})

    return {
        "match_id": req.match_id,
        "jogador_1": perfil_jogador(req.match_id, j1["nome"]),
        "jogador_2": perfil_jogador(req.match_id, j2["nome"]),
        "comparacao": comparacao,
    }

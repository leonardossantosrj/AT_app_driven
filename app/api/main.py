"""API de análise de partidas de futebol (FastAPI + LLM).

Para rodar:  uvicorn app.api.main:app --reload
Documentação interativa: http://127.0.0.1:8000/docs
"""

from fastapi import FastAPI, HTTPException
from requests.exceptions import HTTPError

from app.api.schemas import (
    MatchNarrationRequest,
    MatchNarrationResponse,
    MatchSummaryRequest,
    MatchSummaryResponse,
    PlayerProfileRequest,
    PlayerProfileResponse,
)
from app.core.eventos import extrair_eventos_principais
from app.core.llm import narrar_partida, resumir_partida
from app.core.perfil import perfil_jogador

app = FastAPI(
    title="Análise de Partidas de Futebol",
    description="Sumarização, perfil de jogadores e narração de partidas com dados da StatsBomb e Gemini.",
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

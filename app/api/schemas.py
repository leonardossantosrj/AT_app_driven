"""Modelos Pydantic que validam as entradas e saídas da API."""

from typing import Literal

from pydantic import BaseModel, Field

PARTIDA_EXEMPLO = 3869685  # final da Copa 2022


# ---------- Entradas ----------

class MatchSummaryRequest(BaseModel):
    match_id: int = Field(..., gt=0, description="ID da partida na StatsBomb", examples=[PARTIDA_EXEMPLO])


class PlayerProfileRequest(BaseModel):
    match_id: int = Field(..., gt=0, description="ID da partida na StatsBomb", examples=[PARTIDA_EXEMPLO])
    jogador: str = Field(..., min_length=2, description="Nome, apelido ou parte do nome", examples=["Messi"])


class MatchNarrationRequest(BaseModel):
    match_id: int = Field(..., gt=0, description="ID da partida na StatsBomb", examples=[PARTIDA_EXEMPLO])
    estilo: Literal["formal", "humoristico", "tecnico"] = Field(
        "formal", description="Estilo da narração", examples=["humoristico"]
    )


# ---------- Saídas: narração ----------

class MatchNarrationResponse(BaseModel):
    match_id: int
    estilo: str
    narracao: str


# ---------- Saídas: sumário ----------

class Gol(BaseModel):
    minuto: int
    time: str
    jogador: str | None
    assistencia: str | None
    penalti: bool
    contra: bool


class Cartao(BaseModel):
    minuto: int
    time: str
    jogador: str
    cartao: str


class Substituicao(BaseModel):
    minuto: int
    time: str
    sai: str
    entra: str


class MatchSummaryResponse(BaseModel):
    match_id: int
    times: list[str]
    placar: dict[str, int]
    penaltis: dict[str, int] | None
    gols: list[Gol]
    cartoes: list[Cartao]
    substituicoes: list[Substituicao]
    resumo: str = Field(..., description="Sumarização em texto gerada pelo LLM")


# ---------- Saídas: perfil ----------

class Passes(BaseModel):
    total: int
    certos: int
    precisao_pct: float
    assistencias: int
    passes_para_finalizacao: int


class Finalizacoes(BaseModel):
    total: int
    no_alvo: int
    gols: int
    xg: float


class Defesa(BaseModel):
    desarmes: int
    desarmes_certos: int
    interceptacoes: int
    recuperacoes: int


class Dribles(BaseModel):
    total: int
    certos: int


class Faltas(BaseModel):
    cometidas: int
    sofridas: int


class PlayerProfileResponse(BaseModel):
    nome: str
    apelido: str
    time: str
    numero: int
    posicao: str | None
    titular: bool
    minutos_jogados: int
    passes: Passes
    finalizacoes: Finalizacoes
    defesa: Defesa
    dribles: Dribles
    faltas: Faltas
    cartoes: list[str]

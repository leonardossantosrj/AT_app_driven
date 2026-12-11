"""Uso do LLM (Google Gemini) para transformar os eventos da partida em texto."""

import json
import os
from functools import lru_cache

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

from app.core.dados import PARTIDA_PADRAO
from app.core.eventos import extrair_eventos_principais

load_dotenv()  # lê GOOGLE_API_KEY (e GEMINI_MODEL, se existir) do .env

MODELO = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")

PROMPT_SUMARIO = """Você é um jornalista esportivo brasileiro.
Escreva um resumo curto (um parágrafo, até 5 frases) da partida abaixo, em português.
Diga quem venceu e o placar, cite os autores dos gols e as assistências,
e mencione cartões ou disputa de pênaltis se houver.
Use apenas as informações dos dados; não invente nada.
Use os nomes populares dos jogadores (ex.: "Messi" em vez do nome completo).

Dados da partida (JSON):
{dados}"""


def criar_llm(temperatura: float = 0.3) -> ChatGoogleGenerativeAI:
    return ChatGoogleGenerativeAI(model=MODELO, temperature=temperatura)


@lru_cache(maxsize=16)
def resumir_partida(match_id: int) -> str:
    """Gera a sumarização textual da partida (em cache para economizar chamadas)."""
    eventos = extrair_eventos_principais(match_id)
    dados = json.dumps(eventos, ensure_ascii=False)
    resposta = criar_llm().invoke(PROMPT_SUMARIO.format(dados=dados))
    return resposta.text


if __name__ == "__main__":
    print(resumir_partida(PARTIDA_PADRAO))

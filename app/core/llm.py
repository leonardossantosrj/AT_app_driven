"""Uso do LLM (Google Gemini) para transformar os eventos da partida em texto."""

import json
import os
from functools import lru_cache

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

from app.core.dados import PARTIDA_PADRAO
from app.core.eventos import extrair_eventos_principais, extrair_finalizacoes

load_dotenv()  # lê GOOGLE_API_KEY (e GEMINI_MODEL, se existir) do .env

MODELO = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")
# Usado quando o modelo principal está sobrecarregado (erro 503) ou falha
MODELOS_RESERVA = os.getenv("GEMINI_MODELS_RESERVA", "gemini-3.5-flash-lite,gemini-3.1-flash-lite").split(",")

PROMPT_SUMARIO = """Você é um jornalista esportivo brasileiro.
Escreva um resumo curto (um parágrafo, até 5 frases) da partida abaixo, em português.
Diga quem venceu e o placar, cite os autores dos gols e as assistências,
e mencione cartões ou disputa de pênaltis se houver.
Use apenas as informações dos dados; não invente nada.
Use os nomes populares dos jogadores (ex.: "Messi" em vez do nome completo).

Dados da partida (JSON):
{dados}"""


def criar_llm(temperatura: float = 0.3):
    """Gemini principal, com modelos reserva caso o principal falhe (ex.: erro 503)."""
    # Poucas tentativas e tempo limite no principal, para passar logo para o reserva se ele estiver fora
    principal = ChatGoogleGenerativeAI(model=MODELO, temperature=temperatura, max_retries=1, timeout=60)
    reservas = [
        ChatGoogleGenerativeAI(model=modelo.strip(), temperature=temperatura, max_retries=2, timeout=60)
        for modelo in MODELOS_RESERVA
    ]
    return principal.with_fallbacks(reservas)


@lru_cache(maxsize=16)
def resumir_partida(match_id: int) -> str:
    """Gera a sumarização textual da partida (em cache para economizar chamadas)."""
    eventos = extrair_eventos_principais(match_id)
    dados = json.dumps(eventos, ensure_ascii=False)
    resposta = criar_llm().invoke(PROMPT_SUMARIO.format(dados=dados))
    return resposta.text


# Cada estilo tem sua instrução e sua "temperatura" (mais alta = mais criativo)
ESTILOS = {
    "formal": (
        "Narre de forma formal, técnica e objetiva, como um comentarista de TV sóbrio. "
        "Linguagem correta, sem gírias e sem exageros.",
        0.3,
    ),
    "humoristico": (
        "Narre de forma descontraída e criativa, com humor, trocadilhos e comparações engraçadas, "
        "como um narrador brasileiro empolgado. Pode usar gírias de futebol, mas sem ofender ninguém.",
        0.9,
    ),
    "tecnico": (
        "Faça uma narração analítica e detalhada, como um analista de desempenho. "
        "Comente o volume de finalizações de cada time, a qualidade das chances (xG), "
        "os momentos de virada do jogo e o impacto das substituições e cartões.",
        0.4,
    ),
}

PROMPT_NARRACAO = """Você é um narrador de futebol brasileiro.
{instrucao}

Escreva a narração da partida abaixo em português, em 3 a 5 parágrafos curtos,
seguindo a ordem cronológica: início, principais lances, gols e desfecho.
Use apenas as informações dos dados; não invente lances nem jogadores.
Use os nomes populares dos jogadores (ex.: "Messi" em vez do nome completo).

Eventos principais (JSON):
{eventos}

Finalizações em ordem (JSON):
{finalizacoes}"""


@lru_cache(maxsize=32)
def narrar_partida(match_id: int, estilo: str = "formal") -> str:
    """Gera a narração da partida no estilo escolhido: formal, humoristico ou tecnico."""
    if estilo not in ESTILOS:
        raise ValueError(f"Estilo inválido: {estilo}. Use um de: {', '.join(ESTILOS)}")
    instrucao, temperatura = ESTILOS[estilo]
    prompt = PROMPT_NARRACAO.format(
        instrucao=instrucao,
        eventos=json.dumps(extrair_eventos_principais(match_id), ensure_ascii=False),
        finalizacoes=json.dumps(extrair_finalizacoes(match_id), ensure_ascii=False),
    )
    return criar_llm(temperatura).invoke(prompt).text


if __name__ == "__main__":
    import sys

    # python -m app.core.llm             -> sumarização
    # python -m app.core.llm humoristico -> narração no estilo escolhido
    if len(sys.argv) > 1:
        print(narrar_partida(PARTIDA_PADRAO, sys.argv[1]))
    else:
        print(resumir_partida(PARTIDA_PADRAO))

"""Acesso aos dados abertos da StatsBomb via statsbombpy."""

import warnings
from functools import lru_cache

import pandas as pd
from statsbombpy import sb

# A statsbombpy avisa a cada chamada que estamos usando os dados gratuitos.
warnings.filterwarnings("ignore", message="credentials were not supplied")

# Final da Copa do Mundo 2022: Argentina x França
PARTIDA_PADRAO = 3869685


@lru_cache(maxsize=16)
def carregar_eventos(match_id: int) -> pd.DataFrame:
    """Eventos da partida em DataFrame, guardados em cache para não baixar de novo."""
    return sb.events(match_id=match_id)


@lru_cache(maxsize=16)
def carregar_escalacoes(match_id: int) -> dict:
    """Escalações da partida: {time: DataFrame de jogadores}, em cache."""
    return sb.lineups(match_id=match_id)


def buscar_partida(match_id: int) -> dict:
    """Recebe o ID de uma partida e retorna os dados brutos dela.

    Retorna um dicionário com:
      - eventos: lista de eventos da partida (passes, chutes, cartões...)
      - escalacoes: jogadores de cada time
    """
    eventos = carregar_eventos(match_id)
    escalacoes = carregar_escalacoes(match_id)

    return {
        "match_id": match_id,
        "eventos": eventos.to_dict(orient="records"),
        "escalacoes": {time: df.to_dict(orient="records") for time, df in escalacoes.items()},
    }


if __name__ == "__main__":
    dados = buscar_partida(PARTIDA_PADRAO)
    print(f"Partida {dados['match_id']}: {len(dados['eventos'])} eventos")
    print("Times:", ", ".join(dados["escalacoes"]))
    print("Primeiro evento:", dados["eventos"][0]["type"], "-", dados["eventos"][0]["team"])

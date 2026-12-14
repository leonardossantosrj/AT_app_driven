"""Acesso aos dados abertos da StatsBomb via statsbombpy."""

import warnings
from functools import lru_cache

import pandas as pd
from statsbombpy import sb

# A statsbombpy avisa a cada chamada que estamos usando os dados gratuitos.
warnings.filterwarnings("ignore", message="credentials were not supplied")

# Final da Copa do Mundo 2022: Argentina x França
PARTIDA_PADRAO = 3869685


# A StatsBomb só cria a coluna se o evento existir na partida (ex.: sem cartão por
# comportamento, não há "bad_behaviour_card"). Garantimos que todas existam.
COLUNAS_USADAS = [
    "foul_committed_card", "bad_behaviour_card", "pass_goal_assist", "pass_shot_assist", "pass_recipient",
    "pass_outcome", "shot_outcome", "shot_type", "shot_statsbomb_xg", "shot_key_pass_id", "duel_type",
    "duel_outcome", "dribble_outcome", "substitution_replacement",
]


@lru_cache(maxsize=16)
def carregar_eventos(match_id: int) -> pd.DataFrame:
    """Eventos da partida em DataFrame, guardados em cache para não baixar de novo."""
    eventos = sb.events(match_id=match_id)
    for coluna in COLUNAS_USADAS:
        if coluna not in eventos:
            eventos[coluna] = pd.NA
    return eventos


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

"""Extrai os eventos principais de uma partida: placar, gols, assistências, cartões e substituições."""

import pandas as pd

from app.core.dados import PARTIDA_PADRAO, carregar_eventos

DISPUTA_PENALTIS = 5  # na StatsBomb, o período 5 é a disputa de pênaltis


def _valor(linha, coluna):
    """Devolve o valor da coluna ou None (o DataFrame usa NaN para vazio)."""
    valor = linha.get(coluna)
    return None if pd.isna(valor) else valor


def extrair_eventos_principais(match_id: int) -> dict:
    df = carregar_eventos(match_id)
    times = list(df["team"].dropna().unique())
    jogo = df[df["period"] < DISPUTA_PENALTIS]

    # Quem fez o passe de cada finalização (para achar as assistências)
    autor_do_passe = df[df["type"] == "Pass"].set_index("id")["player"].to_dict()

    gols = []
    for _, linha in jogo[jogo["shot_outcome"] == "Goal"].iterrows():
        passe = _valor(linha, "shot_key_pass_id")
        gols.append({
            "minuto": int(linha["minute"]),
            "time": linha["team"],
            "jogador": linha["player"],
            "assistencia": autor_do_passe.get(passe) if passe else None,
            "penalti": linha.get("shot_type") == "Penalty",
            "contra": False,
        })
    # Gol contra: o evento "Own Goal For" fica com o time que ganhou o gol
    for _, linha in jogo[jogo["type"] == "Own Goal For"].iterrows():
        gols.append({
            "minuto": int(linha["minute"]),
            "time": linha["team"],
            "jogador": None,
            "assistencia": None,
            "penalti": False,
            "contra": True,
        })
    gols.sort(key=lambda g: g["minuto"])

    placar = {time: sum(g["time"] == time for g in gols) for time in times}

    penaltis = None
    disputa = df[(df["period"] == DISPUTA_PENALTIS) & (df["type"] == "Shot")]
    if not disputa.empty:
        penaltis = {time: int(((disputa["team"] == time) & (disputa["shot_outcome"] == "Goal")).sum()) for time in times}

    cartoes = []
    for coluna in ["foul_committed_card", "bad_behaviour_card"]:
        if coluna not in df:
            continue
        for _, linha in df[df[coluna].notna()].iterrows():
            cartoes.append({
                "minuto": int(linha["minute"]),
                "time": linha["team"],
                "jogador": linha["player"],
                "cartao": linha[coluna],
            })
    cartoes.sort(key=lambda c: c["minuto"])

    substituicoes = [
        {
            "minuto": int(linha["minute"]),
            "time": linha["team"],
            "sai": linha["player"],
            "entra": linha["substitution_replacement"],
        }
        for _, linha in df[df["type"] == "Substitution"].iterrows()
    ]

    return {
        "match_id": match_id,
        "times": times,
        "placar": placar,
        "penaltis": penaltis,
        "gols": gols,
        "cartoes": cartoes,
        "substituicoes": substituicoes,
    }


def extrair_finalizacoes(match_id: int) -> list[dict]:
    """Todas as finalizações do jogo (sem a disputa de pênaltis), em ordem.

    Dá ao LLM o "andamento" da partida para a narração, além dos gols.
    """
    df = carregar_eventos(match_id)
    chutes = df[(df["type"] == "Shot") & (df["period"] < DISPUTA_PENALTIS)].sort_values("index")
    return [
        {
            "minuto": int(linha["minute"]),
            "time": linha["team"],
            "jogador": linha["player"],
            "resultado": linha["shot_outcome"],
            "xg": round(float(linha["shot_statsbomb_xg"]), 2),
            "tipo": linha["shot_type"],
        }
        for _, linha in chutes.iterrows()
    ]


if __name__ == "__main__":
    import json

    print(json.dumps(extrair_eventos_principais(PARTIDA_PADRAO), ensure_ascii=False, indent=2))

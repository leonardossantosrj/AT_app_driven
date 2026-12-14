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


# ---------- Filtro de eventos (usado pela interface e pelo agente) ----------

PERIODOS = {1: "1º tempo", 2: "2º tempo", 3: "1º tempo da prorrogação", 4: "2º tempo da prorrogação"}

RESULTADO_CHUTE = {
    "Goal": "gol", "Saved": "defendida", "Saved To Post": "defendida na trave", "Off T": "para fora",
    "Post": "na trave", "Blocked": "bloqueada", "Wayward": "sem direção", "Saved Off Target": "defendida",
}
RESULTADO_DUELO = {"Won": "ganho", "Success In Play": "certo", "Success Out": "certo",
                   "Lost In Play": "perdido", "Lost Out": "perdido"}
NOME_CARTAO = {"Yellow Card": "amarelo", "Second Yellow": "segundo amarelo", "Red Card": "vermelho"}


def _cartao(e):
    return e["foul_committed_card"] if pd.notna(e.get("foul_committed_card")) else e.get("bad_behaviour_card")


# tipo -> (nome para exibir, filtro do DataFrame, descrição de cada evento)
TIPOS_EVENTO = {
    "gol": ("Gols", lambda df: df[((df["type"] == "Shot") & (df["shot_outcome"] == "Goal"))
                                  | (df["type"] == "Own Goal Against")],
            lambda e: "gol contra" if e["type"] == "Own Goal Against"
            else ("gol de pênalti" if e["shot_type"] == "Penalty" else "gol")),
    "assistencia": ("Assistências", lambda df: df[df["pass_goal_assist"] == True],
                    lambda e: f"assistência para {e['pass_recipient']}"),
    "cartao": ("Cartões", lambda df: df[df["foul_committed_card"].notna() | df["bad_behaviour_card"].notna()],
               lambda e: f"cartão {NOME_CARTAO.get(_cartao(e), _cartao(e))}"),
    "finalizacao": ("Finalizações", lambda df: df[df["type"] == "Shot"],
                    lambda e: f"finalização {RESULTADO_CHUTE.get(e['shot_outcome'], e['shot_outcome'])} "
                              f"(xG {e['shot_statsbomb_xg']:.2f})"),
    "substituicao": ("Substituições", lambda df: df[df["type"] == "Substitution"],
                     lambda e: f"sai, entra {e['substitution_replacement']}"),
    "falta": ("Faltas", lambda df: df[df["type"] == "Foul Committed"], lambda e: "falta cometida"),
    "desarme": ("Desarmes", lambda df: df[(df["type"] == "Duel") & (df["duel_type"] == "Tackle")],
                lambda e: f"desarme {RESULTADO_DUELO.get(e['duel_outcome'], e['duel_outcome'])}"),
    "drible": ("Dribles", lambda df: df[df["type"] == "Dribble"],
               lambda e: "drible certo" if e["dribble_outcome"] == "Complete" else "drible errado"),
    "interceptacao": ("Interceptações", lambda df: df[df["type"] == "Interception"], lambda e: "interceptação"),
    "impedimento": ("Impedimentos", lambda df: df[df["type"] == "Offside"], lambda e: "impedimento"),
}


def filtrar_eventos(
    match_id: int,
    tipos: list[str] | None = None,
    jogador: str | None = None,
    time: str | None = None,
    periodo: int | None = None,
) -> pd.DataFrame:
    """Eventos da partida filtrados por tipo, jogador (nome completo), time e tempo.

    Retorna uma tabela com: minuto, tempo, time, jogador, tipo e detalhe, em ordem cronológica.
    A disputa de pênaltis não entra.
    """
    df = carregar_eventos(match_id)
    df = df[df["period"] < DISPUTA_PENALTIS]
    if periodo:
        df = df[df["period"] == periodo]
    if jogador:
        df = df[df["player"] == jogador]
    if time:
        df = df[df["team"].str.lower() == time.lower()]

    partes = []
    for tipo in tipos or list(TIPOS_EVENTO):
        nome, filtrar, descrever = TIPOS_EVENTO[tipo]
        selecionados = filtrar(df)
        if selecionados.empty:
            continue
        partes.append(pd.DataFrame({
            "ordem": selecionados["index"],
            "minuto": selecionados["minute"].astype(int),
            "tempo": selecionados["period"].map(PERIODOS),
            "time": selecionados["team"],
            "jogador": selecionados["player"],
            "tipo": nome,
            "detalhe": selecionados.apply(descrever, axis=1),
        }))
    if not partes:
        return pd.DataFrame(columns=["minuto", "tempo", "time", "jogador", "tipo", "detalhe"])
    return pd.concat(partes).sort_values("ordem").drop(columns="ordem").reset_index(drop=True)


if __name__ == "__main__":
    import json

    print(json.dumps(extrair_eventos_principais(PARTIDA_PADRAO), ensure_ascii=False, indent=2))

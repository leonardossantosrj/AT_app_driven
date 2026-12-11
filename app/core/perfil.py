"""Perfil de jogador: estatísticas de um jogador em uma partida."""

import unicodedata

import pandas as pd

from app.core.dados import PARTIDA_PADRAO, carregar_escalacoes, carregar_eventos

DISPUTA_PENALTIS = 5
CHUTES_NO_ALVO = {"Goal", "Saved", "Saved To Post"}
DESARMES_CERTOS = {"Won", "Success In Play", "Success Out"}


def _normalizar(texto: str) -> str:
    """Minúsculas e sem acento, para achar "messi" em "Lionel Andrés Messi"."""
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return sem_acento.lower().strip()


def _para_minutos(tempo: str) -> float:
    minutos, segundos = tempo.split(":")
    return int(minutos) + int(segundos) / 60


def listar_jogadores(match_id: int) -> list[dict]:
    """Todos os jogadores relacionados para a partida."""
    jogadores = []
    for time, df in carregar_escalacoes(match_id).items():
        for _, linha in df.iterrows():
            jogadores.append({
                "nome": linha["player_name"],
                "apelido": linha["player_nickname"] if pd.notna(linha["player_nickname"]) else linha["player_name"],
                "time": time,
                "numero": int(linha["jersey_number"]),
                "jogou": bool(linha["positions"]),
            })
    return jogadores


def encontrar_jogador(match_id: int, nome: str) -> dict | None:
    """Acha o jogador pelo nome completo, apelido ou parte do nome."""
    busca = _normalizar(nome)
    for jogador in listar_jogadores(match_id):
        if busca in _normalizar(jogador["nome"]) or busca in _normalizar(jogador["apelido"]):
            return jogador
    return None


def _minutos_jogados(match_id: int, jogador: dict) -> int:
    df = carregar_eventos(match_id)
    jogo = df[df["period"] < DISPUTA_PENALTIS]
    fim_do_jogo = (jogo["minute"] + jogo["second"] / 60).max()

    escalacao = carregar_escalacoes(match_id)[jogador["time"]]
    posicoes = escalacao.loc[escalacao["player_name"] == jogador["nome"], "positions"].iloc[0]
    if not posicoes:
        return 0
    entrada = _para_minutos(posicoes[0]["from"])
    saida = _para_minutos(posicoes[-1]["to"]) if posicoes[-1]["to"] else fim_do_jogo
    return round(saida - entrada)


def perfil_jogador(match_id: int, nome: str) -> dict | None:
    """Perfil do jogador na partida, ou None se ele não estiver na partida."""
    jogador = encontrar_jogador(match_id, nome)
    if jogador is None:
        return None

    df = carregar_eventos(match_id)
    ev = df[(df["player"] == jogador["nome"]) & (df["period"] < DISPUTA_PENALTIS)]

    passes = ev[ev["type"] == "Pass"]
    passes_certos = int(passes["pass_outcome"].isna().sum())
    chutes = ev[ev["type"] == "Shot"]
    desarmes = ev[(ev["type"] == "Duel") & (ev["duel_type"] == "Tackle")]
    dribles = ev[ev["type"] == "Dribble"]

    escalacao = carregar_escalacoes(match_id)[jogador["time"]]
    cartoes = escalacao.loc[escalacao["player_name"] == jogador["nome"], "cards"].iloc[0]
    posicoes = escalacao.loc[escalacao["player_name"] == jogador["nome"], "positions"].iloc[0]

    return {
        "nome": jogador["nome"],
        "apelido": jogador["apelido"],
        "time": jogador["time"],
        "numero": jogador["numero"],
        "posicao": posicoes[0]["position"] if posicoes else None,
        "titular": bool(posicoes) and posicoes[0]["start_reason"] == "Starting XI",
        "minutos_jogados": _minutos_jogados(match_id, jogador),
        "passes": {
            "total": len(passes),
            "certos": passes_certos,
            "precisao_pct": round(100 * passes_certos / len(passes), 1) if len(passes) else 0.0,
            "assistencias": int((passes["pass_goal_assist"] == True).sum()),
            "passes_para_finalizacao": int((passes["pass_shot_assist"] == True).sum()),
        },
        "finalizacoes": {
            "total": len(chutes),
            "no_alvo": int(chutes["shot_outcome"].isin(CHUTES_NO_ALVO).sum()),
            "gols": int((chutes["shot_outcome"] == "Goal").sum()),
            "xg": round(float(chutes["shot_statsbomb_xg"].sum()), 2),
        },
        "defesa": {
            "desarmes": len(desarmes),
            "desarmes_certos": int(desarmes["duel_outcome"].isin(DESARMES_CERTOS).sum()),
            "interceptacoes": int((ev["type"] == "Interception").sum()),
            "recuperacoes": int((ev["type"] == "Ball Recovery").sum()),
        },
        "dribles": {
            "total": len(dribles),
            "certos": int((dribles["dribble_outcome"] == "Complete").sum()),
        },
        "faltas": {
            "cometidas": int((ev["type"] == "Foul Committed").sum()),
            "sofridas": int((ev["type"] == "Foul Won").sum()),
        },
        "cartoes": [c["card_type"] for c in cartoes],
    }


if __name__ == "__main__":
    import json

    print(json.dumps(perfil_jogador(PARTIDA_PADRAO, "Messi"), ensure_ascii=False, indent=2))

"""Tabela de estatísticas de todos os jogadores, com filtro opcional por tempo de jogo.

Usada pelo agente (rankings e comparações) e pelos gráficos da interface.
"""

import pandas as pd

from app.core.dados import PARTIDA_PADRAO, carregar_eventos
from app.core.perfil import CHUTES_NO_ALVO, DESARMES_CERTOS, DISPUTA_PENALTIS, listar_jogadores

PERIODOS = {1: "1º tempo", 2: "2º tempo", 3: "1º tempo da prorrogação", 4: "2º tempo da prorrogação"}

# Nome da coluna -> descrição (usado na interface e nas ferramentas do agente)
COLUNAS = {
    "passes": "Passes",
    "passes_certos": "Passes certos",
    "finalizacoes": "Finalizações",
    "finalizacoes_no_alvo": "Finalizações no alvo",
    "gols": "Gols",
    "assistencias": "Assistências",
    "xg": "xG",
    "desarmes_certos": "Desarmes certos",
    "interceptacoes": "Interceptações",
    "recuperacoes": "Recuperações de bola",
    "dribles_certos": "Dribles certos",
    "faltas_cometidas": "Faltas cometidas",
    "faltas_sofridas": "Faltas sofridas",
}


def estatisticas_jogadores(match_id: int, periodo: int | None = None) -> pd.DataFrame:
    """Uma linha por jogador que entrou em campo, com as estatísticas de COLUNAS.

    periodo: 1 ou 2 (tempos normais), 3 ou 4 (prorrogação), None = jogo todo.
    A disputa de pênaltis nunca entra.
    """
    df = carregar_eventos(match_id)
    df = df[df["period"] < DISPUTA_PENALTIS]
    if periodo is not None:
        df = df[df["period"] == periodo]

    jogadores = pd.DataFrame([j for j in listar_jogadores(match_id) if j["jogou"]])
    linhas = []
    for _, j in jogadores.iterrows():
        ev = df[df["player"] == j["nome"]]
        passes = ev[ev["type"] == "Pass"]
        chutes = ev[ev["type"] == "Shot"]
        desarmes = ev[(ev["type"] == "Duel") & (ev["duel_type"] == "Tackle")]
        linhas.append({
            "jogador": j["apelido"],
            "time": j["time"],
            "passes": len(passes),
            "passes_certos": int(passes["pass_outcome"].isna().sum()),
            "finalizacoes": len(chutes),
            "finalizacoes_no_alvo": int(chutes["shot_outcome"].isin(CHUTES_NO_ALVO).sum()),
            "gols": int((chutes["shot_outcome"] == "Goal").sum()),
            "assistencias": int((passes["pass_goal_assist"] == True).sum()),
            "xg": round(float(chutes["shot_statsbomb_xg"].sum()), 2),
            "desarmes_certos": int(desarmes["duel_outcome"].isin(DESARMES_CERTOS).sum()),
            "interceptacoes": int((ev["type"] == "Interception").sum()),
            "recuperacoes": int((ev["type"] == "Ball Recovery").sum()),
            "dribles_certos": int(((ev["type"] == "Dribble") & (ev["dribble_outcome"] == "Complete")).sum()),
            "faltas_cometidas": int((ev["type"] == "Foul Committed").sum()),
            "faltas_sofridas": int((ev["type"] == "Foul Won").sum()),
        })
    return pd.DataFrame(linhas)


if __name__ == "__main__":
    tabela = estatisticas_jogadores(PARTIDA_PADRAO, periodo=1)
    print("Mais finalizações no 1º tempo:")
    print(tabela.nlargest(5, "finalizacoes")[["jogador", "time", "finalizacoes"]].to_string(index=False))

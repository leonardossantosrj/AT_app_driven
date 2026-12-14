import json
import unicodedata

import pandas as pd
from langchain_core.tools import Tool

from app.core.estatisticas import COLUNAS, estatisticas_jogadores
from app.core.eventos import PERIODOS, TIPOS_EVENTO, extrair_eventos_principais, filtrar_eventos
from app.core.perfil import encontrar_jogador, perfil_jogador

MAX_LINHAS = 25


def _ler_parametros(texto: str) -> dict:
    """Transforma "tipo=gol; tempo=1" em {"tipo": "gol", "tempo": "1"}."""
    parametros = {}
    for parte in texto.replace("\n", ";").split(";"):
        if "=" in parte:
            chave, valor = parte.split("=", 1)
            parametros[chave.strip().strip("'\"").lower()] = valor.strip().strip("'\"")
    return parametros


def _normalizar_tipo(tipo: str) -> str:
    """Aceita acento e plural: "Finalizações" -> "finalizacao", "cartões" -> "cartao"."""
    tipo = unicodedata.normalize("NFKD", tipo).encode("ascii", "ignore").decode().lower().strip()
    if tipo.endswith("oes"):
        return tipo[:-3] + "ao"
    return tipo[:-1] if tipo.endswith("s") else tipo


def _ler_periodo(valor: str | None) -> int | None:
    if not valor:
        return None
    try:
        periodo = int(valor)
    except ValueError:
        raise ValueError(f"tempo inválido: {valor}. Use 1, 2, 3 ou 4.")
    if periodo not in PERIODOS:
        raise ValueError(f"tempo inválido: {valor}. Use 1, 2, 3 ou 4.")
    return periodo


def criar_ferramentas(match_id: int) -> list[Tool]:
    """Cria as ferramentas já "presas" à partida escolhida na interface."""

    def resumo_da_partida(_: str = "") -> str:
        return json.dumps(extrair_eventos_principais(match_id), ensure_ascii=False)

    def consultar_eventos(entrada: str) -> str:
        p = _ler_parametros(entrada)
        tipo = _normalizar_tipo(p.get("tipo", ""))
        if tipo not in TIPOS_EVENTO:
            return f"Tipo inválido: '{tipo}'. Use um de: {', '.join(TIPOS_EVENTO)}."
        try:
            periodo = _ler_periodo(p.get("tempo"))
        except ValueError as erro:
            return str(erro)

        nome_jogador = None
        if p.get("jogador"):
            jogador = encontrar_jogador(match_id, p["jogador"])
            if jogador is None:
                return f"Jogador '{p['jogador']}' não encontrado na partida."
            nome_jogador = jogador["nome"]

        eventos = filtrar_eventos(match_id, [tipo], nome_jogador, p.get("time"), periodo)
        if eventos.empty:
            return "Nenhum evento encontrado com esses filtros."
        linhas = [
            f"{e['minuto']}' ({e['tempo']}) - {e['jogador']} ({e['time']}): {e['detalhe']}"
            for _, e in eventos.head(MAX_LINHAS).iterrows()
        ]
        cabecalho = f"{len(eventos)} evento(s) encontrado(s)"
        if len(eventos) > MAX_LINHAS:
            cabecalho += f" (mostrando os {MAX_LINHAS} primeiros)"
        return cabecalho + ":\n" + "\n".join(linhas)

    def ranking_estatistica(entrada: str) -> str:
        p = _ler_parametros(entrada)
        coluna = p.get("estatistica", "")
        if coluna not in COLUNAS:
            return f"Estatística inválida: '{coluna}'. Use uma de: {', '.join(COLUNAS)}."
        try:
            periodo = _ler_periodo(p.get("tempo"))
        except ValueError as erro:
            return str(erro)
        tabela = estatisticas_jogadores(match_id, periodo)
        if p.get("time"):
            tabela = tabela[tabela["time"].str.lower() == p["time"].lower()]
        ordenada = tabela.sort_values(coluna, ascending=False)
        quantidade = int(p.get("quantidade", 5))
        top = ordenada.head(quantidade)
        corte = top[coluna].iloc[-1] if not top.empty else 0
        if corte > 0:  # inclui quem empatou com o último (mas nunca a lista de quem tem zero)
            top = ordenada[ordenada[coluna] >= corte]
        escopo = PERIODOS[periodo] if periodo else "jogo todo (sem pênaltis)"
        return f"Ranking de {COLUNAS[coluna]} - {escopo}:\n" + top[["jogador", "time", coluna]].to_string(index=False)

    def comparar_jogadores(entrada: str) -> str:
        nomes = [n.strip() for n in entrada.replace(" e ", ",").split(",") if n.strip()]
        if len(nomes) != 2:
            return "Informe exatamente dois jogadores separados por vírgula. Ex.: Messi, Mbappé"
        perfis = [perfil_jogador(match_id, nome) for nome in nomes]
        for nome, perfil in zip(nomes, perfis):
            if perfil is None:
                return f"Jogador '{nome}' não encontrado na partida."
        tabela = estatisticas_jogadores(match_id).set_index("jogador")
        a, b = (pf["apelido"] for pf in perfis)
        comparacao = pd.DataFrame({
            "estatistica": ["Minutos jogados"] + list(COLUNAS.values()),
            a: [perfis[0]["minutos_jogados"]] + [f"{tabela.loc[a, c]:g}" for c in COLUNAS],
            b: [perfis[1]["minutos_jogados"]] + [f"{tabela.loc[b, c]:g}" for c in COLUNAS],
        })
        return comparacao.to_string(index=False)

    def perfil_de_jogador(nome: str) -> str:
        perfil = perfil_jogador(match_id, nome.strip().strip("'\""))
        if perfil is None:
            return f"Jogador '{nome}' não encontrado na partida."
        return json.dumps(perfil, ensure_ascii=False)

    return [
        Tool(
            name="resumo_da_partida",
            func=resumo_da_partida,
            description="Placar, pênaltis, gols (com assistências), cartões e substituições da partida. "
                        "Não precisa de entrada.",
        ),
        Tool(
            name="consultar_eventos",
            func=consultar_eventos,
            description="Lista eventos específicos da partida com minuto e jogador. Entrada no formato "
                        "'tipo=<tipo>; jogador=<nome>; tempo=<1-4>; time=<time>' (só tipo é obrigatório). "
                        f"Tipos: {', '.join(TIPOS_EVENTO)}. Tempo: 1 e 2 = tempos normais, 3 e 4 = prorrogação.",
        ),
        Tool(
            name="ranking_estatistica",
            func=ranking_estatistica,
            description="Ranking dos jogadores em uma estatística (quem teve mais...). Entrada no formato "
                        "'estatistica=<coluna>; tempo=<1-4>; time=<time>; quantidade=<n>' (só estatistica é "
                        f"obrigatória). Colunas: {', '.join(COLUNAS)}.",
        ),
        Tool(
            name="comparar_jogadores",
            func=comparar_jogadores,
            description="Compara as estatísticas de dois jogadores lado a lado. "
                        "Entrada: os dois nomes separados por vírgula. Ex.: 'Messi, Mbappé'.",
        ),
        Tool(
            name="perfil_de_jogador",
            func=perfil_de_jogador,
            description="Perfil completo de um jogador (posição, minutos, passes, finalizações, defesa, "
                        "cartões). Entrada: nome ou apelido do jogador.",
        ),
    ]

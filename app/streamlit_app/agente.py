"""Agente ReAct (LangChain) que responde perguntas sobre a partida usando as ferramentas."""

from langchain_classic.agents import AgentExecutor, create_react_agent
from langchain_classic.memory import ConversationBufferMemory
from langchain_core.prompts import PromptTemplate

from app.core.eventos import extrair_eventos_principais
from app.core.llm import criar_llm
from app.streamlit_app.ferramentas import criar_ferramentas

# Prompt no formato ReAct: o agente alterna entre Thought (raciocinar),
# Action (usar uma ferramenta) e Observation (ler o resultado) até chegar à resposta.
# As palavras-chave ficam em inglês porque é o que o LangChain procura no texto do modelo.
MODELO_PROMPT = """Você é um analista de futebol. Responda perguntas sobre a partida {partida}.
Responda sempre em português, de forma curta e direta, citando os números.
Use SEMPRE as ferramentas para obter os dados; nunca invente estatísticas.
Use os nomes populares dos jogadores (ex.: "Messi" em vez do nome completo).
Nos filtros das ferramentas, escreva os times exatamente assim: {times}.
Em rankings, peça pelo menos quantidade=5 e, se houver empate no topo, cite todos os empatados.
"Primeiro tempo" é tempo=1, "segundo tempo" é tempo=2; prorrogação é tempo=3 e tempo=4.

Você tem acesso às seguintes ferramentas:

{tools}

Use exatamente este formato:

Question: a pergunta do usuário
Thought: pense no que fazer
Action: a ferramenta a usar, uma de [{tool_names}]
Action Input: a entrada da ferramenta
Observation: o resultado da ferramenta
... (Thought/Action/Action Input/Observation podem se repetir)
Thought: agora sei a resposta final
Final Answer: a resposta final para o usuário

Histórico da conversa:
{chat_history}

Question: {input}
Thought:{agent_scratchpad}"""


def criar_agente(match_id: int) -> AgentExecutor:
    """Monta o agente ReAct, com memória, para a partida escolhida."""
    eventos = extrair_eventos_principais(match_id)
    time_a, time_b = eventos["times"]
    ferramentas = criar_ferramentas(match_id)

    prompt = PromptTemplate.from_template(MODELO_PROMPT).partial(partida=f"{time_a} x {time_b}", times=f"{time_a}, {time_b}")
    agente = create_react_agent(criar_llm(temperatura=0), ferramentas, prompt)

    # Memória conversacional: guarda perguntas e respostas e as coloca em {chat_history}
    memoria = ConversationBufferMemory(memory_key="chat_history", input_key="input", output_key="output")

    return AgentExecutor(
        agent=agente,
        tools=ferramentas,
        memory=memoria,
        verbose=True,  # mostra o Thought/Action/Observation no terminal
        handle_parsing_errors=True,  # se o modelo sair do formato, pede para ele corrigir
        max_iterations=8,  # evita que o agente fique em loop
        return_intermediate_steps=True,  # devolve os passos para a interface mostrar
    )


if __name__ == "__main__":
    import sys

    from app.core.dados import PARTIDA_PADRAO

    pergunta = " ".join(sys.argv[1:]) or "Quem deu mais passes na partida?"
    resposta = criar_agente(PARTIDA_PADRAO).invoke({"input": pergunta})
    print("\nRESPOSTA:", resposta["output"])

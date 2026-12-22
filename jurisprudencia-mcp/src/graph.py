"""
Ensamblado y compilación del StateGraph en LangGraph con Memoria y Checkpointing.
Integra context_node, router_node, agentes, subsunción fáctica y persistencia de sesiones por thread_id.
"""

from typing import List

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from src.nodes.context_node import context_node
from src.nodes.conversacion_node import conversacion_node
from src.nodes.estructuracion_jurisprudencia_node import estructuracion_jurisprudencia_node
from src.nodes.grounding_node import grounding_check_node
from src.nodes.jurisprudencia_node import jurisprudencia_node
from src.nodes.leyes_node import leyes_node
from src.nodes.router_node import router_node
from src.nodes.sintesis_node import sintesis_node
from src.nodes.subsuncion_node import subsuncion_node
from src.state import LegalGraphState


def route_decision(state: LegalGraphState) -> List[str]:
    """Retorna la lista de nodos seleccionados por el router."""
    return state.get("selected_nodes", ["conversacion_node"])

def create_legal_graph():
    """Construye y compila el grafo de asistencia legal AFIRUIS con Checkpointer."""
    workflow = StateGraph(LegalGraphState)

    # 1. Registrar Nodos
    workflow.add_node("context_node", context_node)
    workflow.add_node("router_node", router_node)
    workflow.add_node("conversacion_node", conversacion_node)
    workflow.add_node("jurisprudencia_node", jurisprudencia_node)
    workflow.add_node("estructuracion_jurisprudencia", estructuracion_jurisprudencia_node)
    workflow.add_node("leyes_node", leyes_node)
    workflow.add_node("subsuncion_node", subsuncion_node)
    workflow.add_node("sintesis_node", sintesis_node)
    workflow.add_node("grounding_check_node", grounding_check_node)

    # 2. Conectar Flujo Inicial (START -> Contextualizador -> Router)
    workflow.add_edge(START, "context_node")
    workflow.add_edge("context_node", "router_node")

    # 3. Ramificación Condicional Dinámica
    workflow.add_conditional_edges(
        "router_node",
        route_decision,
        {
            "conversacion_node": "conversacion_node",
            "jurisprudencia_node": "jurisprudencia_node",
            "leyes_node": "leyes_node",
        }
    )

    # 4. Flujo Conversacional -> Fin
    workflow.add_edge("conversacion_node", END)

    # 5. Flujo Jurisprudencial y Convergencia Jurídica (Fan-In -> Estructuración -> Subsunción -> Síntesis)
    workflow.add_edge("jurisprudencia_node", "estructuracion_jurisprudencia")
    workflow.add_edge("leyes_node", "estructuracion_jurisprudencia")
    workflow.add_edge("estructuracion_jurisprudencia", "subsuncion_node")
    workflow.add_edge("subsuncion_node", "sintesis_node")

    # 6. Verificación de Grounding y Fin
    workflow.add_edge("sintesis_node", "grounding_check_node")
    workflow.add_edge("grounding_check_node", END)

    # Compilar con MemorySaver para persistir la conversación por thread_id
    memory = MemorySaver()
    return workflow.compile(checkpointer=memory)

# Instancia compilada con memoria
legal_assistant_app = create_legal_graph()

"""
Nodo Enrutador Híbrido (Regex Tier 1 + LLM Tier 2).
Utiliza la consulta contextualizada para decidir qué array de nodos activar.
"""

import re
from typing import Any, Dict, List, Literal

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from src.config import get_llm, get_structured_llm
from src.state import LegalGraphState

SALUDOS_EXACTOS = {
    "hola", "buen dia", "buenos dias", "buenas tardes", "buenas noches",
    "que tal", "hi", "hello", "como estas", "quien eres", "como te llamas",
    "ayuda", "help", "gracias", "muchas gracias", "chau", "adios", "afiruis"
}

PATRON_SOLO_RESOLUCION = r"^\s*(as/\d+/\d+|auto\s+supremo\s+\d+/\d+|scp\s+\d+/\d+(?:-[a-z0-9]+)?|sc\s+\d+/\d+(?:-[a-z0-9]+)?|dcp\s+\d+/\d+|ac\s+\d+/\d+)\s*$"

class RouterDecision(BaseModel):
    """Decisión estructurada de selección de nodos de ejecución."""
    selected_nodes: List[Literal["conversacion_node", "jurisprudencia_node", "leyes_node"]] = Field(
        description=(
            "Array con los nombres exactos de los nodos que deben ejecutarse:\n"
            "- ['conversacion_node']: Saludos, charla casual, preguntas personales, agradecimientos o temas fuera de contexto.\n"
            "- ['jurisprudencia_node']: Si la consulta requiere buscar fallos, precedentes, doctrina, autos supremos del TSJ o sentencias constitucionales del TCP.\n"
            "- ['leyes_node']: Si la consulta requiere buscar artículos, códigos o leyes en Lexivox.\n"
            "- ['jurisprudencia_node', 'leyes_node']: Para casos prácticos sustantivos, litigios o dudas jurídicas complejas."
        )
    )

ROUTER_SYSTEM_PROMPT = """Eres el orquestador inteligente del sistema legal AFIRUIS (Bolivia).
Tu función es decidir qué nodos deben activarse para resolver la consulta del usuario.

Nodos Disponibles:
1. `conversacion_node`: Para saludos, preguntas sobre ti, charla casual o temas no jurídicos.
2. `jurisprudencia_node`: Para buscar fallos, doctrina y precedentes en las bases de datos judiciales (TSJ y TCP).
3. `leyes_node`: Para buscar artículos y leyes bolivianas en Lexivox / Gaceta Oficial.

REGLAS:
- Si es charla casual o no legal -> devuelve `['conversacion_node']`.
- Si es un caso legal real o consulta de derecho boliviano -> incluye `['jurisprudencia_node', 'leyes_node']`.
- Si pide expresamente solo jurisprudencia -> devuelve `['jurisprudencia_node']`.
- Si pide expresamente solo artículos de una ley -> devuelve `['leyes_node']`.
"""

def router_node(state: LegalGraphState) -> Dict[str, Any]:
    """
    Enrutador híbrido que evalúa Tier 1 (Regex) y Tier 2 (LLM) sobre la consulta contextualizada.
    """
    # Usar la consulta contextualizada que preserva el hilo histórico
    active_query = state.get("contextualized_query") or state.get("query", "").strip()
    clean_query = re.sub(r'^[¿?¡!.,;\s]+|[¿?¡!.,;\s]+$', '', active_query).lower()

    # -------------------------------------------------------------------------
    # TIER 1: Filtro Regex / Determinista Rápido
    # -------------------------------------------------------------------------
    if clean_query in SALUDOS_EXACTOS:
        return {"selected_nodes": ["conversacion_node"]}

    if re.match(PATRON_SOLO_RESOLUCION, clean_query):
        return {"selected_nodes": ["jurisprudencia_node"]}

    # -------------------------------------------------------------------------
    # TIER 2: Clasificación Semántica con LLM
    # -------------------------------------------------------------------------
    llm = get_llm(temperature=0.0, node_name="router_node")
    structured_router = get_structured_llm(llm, RouterDecision)

    messages = [
        SystemMessage(content=ROUTER_SYSTEM_PROMPT),
        HumanMessage(content=f"Consulta del usuario a enrutar: \"{active_query}\"")
    ]

    try:
        decision = structured_router.invoke(messages)
        selected = decision.selected_nodes
        if not selected:
            selected = ["jurisprudencia_node", "leyes_node"]
    except Exception:
        selected = ["jurisprudencia_node", "leyes_node"]

    return {"selected_nodes": selected}

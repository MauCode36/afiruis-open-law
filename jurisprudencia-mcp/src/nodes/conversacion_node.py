"""
Nodo de Conversación General y Orientación (AFIRUIS).
Atiende saludos, dudas de capacidades y preguntas generales preservando el historial.
"""

from typing import Any, Dict

from langchain_core.messages import AIMessage, SystemMessage

from src.config import get_llm
from src.prompts import AFIRUIS_CONVERSACION_PROMPT
from src.state import LegalGraphState


def conversacion_node(state: LegalGraphState) -> Dict[str, Any]:
    """
    Responde a mensajes conversacionales teniendo en cuenta el historial reciente.
    """
    history = state.get("messages", [])

    llm = get_llm(temperature=0.3, node_name="conversacion_node")

    # Preparar mensajes incluyendo el prompt del sistema y los últimos mensajes
    llm_messages = [SystemMessage(content=AFIRUIS_CONVERSACION_PROMPT)]
    for msg in history[-4:]:
        llm_messages.append(msg)

    try:
        response = llm.invoke(llm_messages)
        answer_text = response.text
    except Exception:
        answer_text = (
            "¡Hola! Soy **AFIRUIS**, tu asistente legal especializada en el Derecho Boliviano.\n\n"
            "Puedo ayudarte a buscar jurisprudencia del Tribunal Supremo de Justicia (TSJ) "
            "y consultar leyes y códigos en Lexivox.\n\n"
            "¿Sobre qué caso o figura jurídica deseas investigar?"
        )

    return {
        "sintesis": answer_text,
        "final_answer": answer_text,
        "grounding_passed": True,
        "messages": [AIMessage(content=answer_text)]
    }

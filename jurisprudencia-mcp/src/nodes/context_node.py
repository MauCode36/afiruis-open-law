"""
Nodo Contextualizador y Reformulador de Consulta (Context / Query Rewriter).
Examina el historial de mensajes de la sesión para transformar preguntas de seguimiento
(ej. '¿y qué plazo tiene?', '¿en qué artículo dice eso?') en consultas jurídicas auto-contenidas.
"""

from typing import Any, Dict

from langchain_core.messages import HumanMessage, SystemMessage

from src.config import get_llm
from src.state import LegalGraphState

CONTEXT_REWRITER_PROMPT = """Eres el módulo de memoria y contexto de AFIRUIS (Asistente Legal de Bolivia).
Tu tarea es analizar el historial de conversación y la última pregunta del usuario para reformularla en una consulta jurídica auto-contenida.

REGLAS DE REFORMULACIÓN:
1. Si la última pregunta hace referencia a temas discutidos antes (ej. "¿cuál es el plazo máximo?", "¿y qué pasa si no se registra?", "¿qué artículo dice eso?"), reformúlala incluyendo el contexto específico (ej. "¿Cuál es el plazo máximo del contrato de anticresis en Bolivia?").
2. Si la última pregunta ya es auto-contenida, es un saludo ("hola"), una pregunta personal ("cómo estás"), o un agradecimiento ("gracias"), DEVUÉLVELA EXACTAMENTE IGUAL sin agregar explicaciones ni modificarla.
3. NUNCA respondas a la pregunta; únicamente devuelve la consulta reformulada en una sola línea limpia.
"""

def context_node(state: LegalGraphState) -> Dict[str, Any]:
    """
    Analiza el historial de mensajes para generar la 'contextualized_query'.
    """
    raw_query = state.get("query", "").strip()
    messages = state.get("messages", [])

    # 1. Si no hay historial previo o solo hay 1 mensaje (primer turno)
    if len(messages) <= 1:
        return {"contextualized_query": raw_query}

    # 2. Si la consulta es trivial o saludo simple
    if raw_query.lower() in ["hola", "buenos dias", "buenas tardes", "gracias", "muchas gracias", "ok", "entendido", "chau", "adios"]:
        return {"contextualized_query": raw_query}

    # 3. Reformulación con LLM considerando los últimos 4 turnos
    llm = get_llm(temperature=0.0, node_name="context_node")

    # Construir resumen del historial reciente
    history_lines = []
    for msg in messages[-5:-1]:
        role = "Usuario" if msg.type == "human" else "AFIRUIS"
        content_preview = msg.content[:300] + ("..." if len(msg.content) > 300 else "")
        history_lines.append(f"{role}: {content_preview}")

    history_text = "\n".join(history_lines)

    prompt_input = f"""=== HISTORIAL RECIENTE ===
{history_text}

=== ÚLTIMA CONSULTA DEL USUARIO ===
{raw_query}

CONSULTA REFORMULADA (Auto-contenida):"""

    try:
        response = llm.invoke([
            SystemMessage(content=CONTEXT_REWRITER_PROMPT),
            HumanMessage(content=prompt_input)
        ])
        contextualized = response.text.strip().strip('"').strip("'")
        if not contextualized:
            contextualized = raw_query
    except Exception:
        contextualized = raw_query

    return {"contextualized_query": contextualized}

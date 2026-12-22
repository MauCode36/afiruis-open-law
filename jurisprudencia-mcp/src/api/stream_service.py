"""
Servicio de orquestación y Streaming SSE para AFIRUIS.
Ejecuta el grafo de LangGraph emitiendo eventos de estado en vivo,
datos intermedios, análisis dogmático, dictamen y grounding.
"""

import json
import time
import uuid
from typing import Any, AsyncGenerator, Dict, Optional

from langchain_core.messages import HumanMessage

from src.api.schemas import ChatResponse, VerifiedCitation
from src.graph import legal_assistant_app

NODE_DESCRIPTIONS = {
    "context_node": "🧠 Analizando memoria histórica y contextualizando consulta...",
    "router_node": "🚦 Enrutando consulta jurídica según materia y complejidad...",
    "conversacion_node": "💬 Generando respuesta conversacional y orientación...",
    "jurisprudencia_node": "🔎 Consultando precedentes del TSJ en PostgreSQL...",
    "estructuracion_jurisprudencia": "⚙️ Descomponiendo dogmáticamente fallos (Ratio Decidendi / Tesis)...",
    "leyes_node": "📜 Buscando y extrayendo legislación vigente en Lexivox...",
    "sintesis_node": "✍️ Redactando dictamen jurídico estructurado...",
    "grounding_check_node": "🔍 Auditando citas y fuentes oficiales (Grounding Check)...",
}

def format_sse_event(event_type: str, data: Any) -> str:
    """Formatea un evento con la especificación Server-Sent Events (SSE)."""
    if isinstance(data, (dict, list)):
        payload = json.dumps(data, ensure_ascii=False)
    else:
        payload = str(data)
    return f"event: {event_type}\ndata: {payload}\n\n"

async def astream_afiruis_events(
    query: str,
    session_id: Optional[str] = None,
    materia: Optional[str] = None
) -> AsyncGenerator[str, None]:
    """
    Generador asíncrono SSE que emite el ciclo de vida completo y tokens progresivos en AFIRUIS:
    1. 'session': Identificador de sesión y parámetros iniciales.
    2. 'status': Notificaciones en vivo del paso/nodo que se está ejecutando.
    3. 'context': Consulta reformulada con memoria multi-turno.
    4. 'routing': Array de nodos seleccionados para ejecución.
    5. 'data': Resultados intermedios (precedentes TSJ, análisis dogmático, leyes Lexivox).
    6. 'token': Token a token de la respuesta redactada en tiempo real.
    7. 'grounding': Resultado de la verificación determinística de citas.
    8. 'done': Dictamen final consolidado y métricas de ejecución.
    9. 'error': Reporte de fallas o excepciones.
    """
    start_time = time.time()
    session = session_id or f"session_{uuid.uuid4().hex[:8]}"
    config = {"configurable": {"thread_id": session}}

    # 1. Notificar inicio de sesión
    yield format_sse_event("session", {
        "session_id": session,
        "query": query,
        "materia": materia,
        "timestamp": time.time()
    })

    inputs = {
        "query": query,
        "messages": [HumanMessage(content=query)],
        "materia_filter": materia,
        "selected_nodes": [],
        "jurisprudencia_results": [],
        "analisis_estructurado": [],
        "leyes_results": [],
        "errors": []
    }

    accumulated: Dict[str, Any] = {
        "session_id": session,
        "query": query,
        "contextualized_query": query,
        "selected_nodes": [],
        "jurisprudencia_results": [],
        "analisis_estructurado": [],
        "leyes_results": [],
        "sintesis": "",
        "final_answer": "",
        "grounding_passed": True,
        "verified_citations": [],
        "errors": []
    }

    try:
        # Notificar primer paso
        node_start_times: Dict[str, float] = {"context_node": time.time()}
        node_durations: Dict[str, float] = {}

        yield format_sse_event("status", {
            "node": "context_node",
            "message": NODE_DESCRIPTIONS["context_node"],
            "timestamp": time.time()
        })

        seen_nodes_started = {"context_node"}

        async for event in legal_assistant_app.astream_events(inputs, config=config, version="v2"):
            ev_type = event.get("event")
            name = event.get("name")
            data = event.get("data", {})
            metadata = event.get("metadata", {})
            langgraph_node = metadata.get("langgraph_node")

            # 1. Nodo inicia
            if ev_type == "on_chain_start" and name in NODE_DESCRIPTIONS:
                if name not in seen_nodes_started:
                    seen_nodes_started.add(name)
                    node_start_times[name] = time.time()
                    yield format_sse_event("status", {
                        "node": name,
                        "message": NODE_DESCRIPTIONS[name],
                        "timestamp": time.time()
                    })

            # 2. Token LLM en streaming (progresivo)
            elif ev_type == "on_chat_model_stream" and langgraph_node in ["sintesis_node", "conversacion_node"]:
                chunk = data.get("chunk")
                content = getattr(chunk, "content", "")
                if content:
                    yield format_sse_event("token", {
                        "token": content,
                        "node": langgraph_node
                    })

            # 3. Nodo finaliza
            elif ev_type == "on_chain_end" and name in NODE_DESCRIPTIONS:
                st = node_start_times.get(name, start_time)
                node_elapsed = round(time.time() - st, 2)
                node_durations[name] = node_elapsed

                # Emitir tiempo de ejecución específico de este nodo
                yield format_sse_event("node_timing", {
                    "node": name,
                    "elapsed": node_elapsed,
                    "timestamp": time.time()
                })

                output = data.get("output", {})
                if isinstance(output, dict):
                    for k, v in output.items():
                        if k in ["jurisprudencia_results", "analisis_estructurado", "leyes_results", "errors"]:
                            if isinstance(v, list):
                                accumulated[k].extend(v)
                        else:
                            accumulated[k] = v

                if name == "context_node":
                    ctx_query = output.get("contextualized_query", query) if isinstance(output, dict) else query
                    accumulated["contextualized_query"] = ctx_query
                    yield format_sse_event("context", {
                        "original_query": query,
                        "contextualized_query": ctx_query
                    })

                elif name == "router_node":
                    selected = output.get("selected_nodes", []) if isinstance(output, dict) else []
                    accumulated["selected_nodes"] = selected
                    yield format_sse_event("routing", {
                        "selected_nodes": selected
                    })

                elif name == "jurisprudencia_node":
                    results = output.get("jurisprudencia_results", []) if isinstance(output, dict) else []
                    yield format_sse_event("data", {
                        "type": "jurisprudencia",
                        "count": len(results),
                        "items": results
                    })

                elif name == "estructuracion_jurisprudencia":
                    analisis_list = output.get("analisis_estructurado", []) if isinstance(output, dict) else []
                    dumped = [
                        a.model_dump() if hasattr(a, "model_dump") else a
                        for a in analisis_list
                    ]
                    yield format_sse_event("data", {
                        "type": "analisis_estructurado",
                        "count": len(dumped),
                        "items": dumped
                    })

                elif name == "leyes_node":
                    leyes = output.get("leyes_results", []) if isinstance(output, dict) else []
                    yield format_sse_event("data", {
                        "type": "leyes",
                        "count": len(leyes),
                        "items": leyes
                    })

                elif name == "sintesis_node":
                    sintesis = output.get("sintesis", "") if isinstance(output, dict) else ""
                    accumulated["sintesis"] = sintesis

                elif name == "grounding_check_node":
                    if isinstance(output, dict):
                        passed = output.get("grounding_passed", True)
                        citations = output.get("verified_citations", [])
                        final_ans = output.get("final_answer", "")
                        accumulated["grounding_passed"] = passed
                        accumulated["verified_citations"] = citations
                        accumulated["final_answer"] = final_ans
                        yield format_sse_event("grounding", {
                            "grounding_passed": passed,
                            "verified_citations": citations
                        })

                elif name == "conversacion_node":
                    if isinstance(output, dict):
                        final_ans = output.get("final_answer", "")
                        accumulated["final_answer"] = final_ans
                        accumulated["sintesis"] = final_ans

        # Consolidar respuesta final
        if not accumulated.get("final_answer"):
            accumulated["final_answer"] = accumulated.get("sintesis", "No se generó respuesta.")

        elapsed = time.time() - start_time

        # Emitir evento final 'done'
        yield format_sse_event("done", {
            "session_id": session,
            "query": query,
            "contextualized_query": accumulated.get("contextualized_query"),
            "selected_nodes": accumulated.get("selected_nodes", []),
            "final_answer": accumulated.get("final_answer", ""),
            "grounding_passed": accumulated.get("grounding_passed", True),
            "verified_citations": accumulated.get("verified_citations", []),
            "jurisprudencia_count": len(accumulated.get("jurisprudencia_results", [])),
            "analisis_estructurado_count": len(accumulated.get("analisis_estructurado", [])),
            "leyes_count": len(accumulated.get("leyes_results", [])),
            "node_durations": node_durations,
            "errors": accumulated.get("errors", []),
            "execution_time_seconds": round(elapsed, 3)
        })

    except Exception as e:
        yield format_sse_event("error", {
            "message": f"Error en procesamiento del grafo: {str(e)}",
            "session_id": session,
            "timestamp": time.time()
        })


def run_afiruis_sync(
    query: str,
    session_id: Optional[str] = None,
    materia: Optional[str] = None
) -> ChatResponse:
    """
    Ejecución síncrona/bloqueante del asistente AFIRUIS retornando un ChatResponse.
    """
    start_time = time.time()
    session = session_id or f"session_{uuid.uuid4().hex[:8]}"
    config = {"configurable": {"thread_id": session}}

    inputs = {
        "query": query,
        "messages": [HumanMessage(content=query)],
        "materia_filter": materia,
        "selected_nodes": [],
        "jurisprudencia_results": [],
        "analisis_estructurado": [],
        "leyes_results": [],
        "errors": []
    }

    final_state = legal_assistant_app.invoke(inputs, config=config)
    elapsed = time.time() - start_time

    raw_citations = final_state.get("verified_citations", [])
    verified_cites = [
        VerifiedCitation(
            cita=c.get("cita", ""),
            estado=c.get("estado", "VERIFICADA"),
            link=c.get("link")
        ) for c in raw_citations
    ]

    return ChatResponse(
        session_id=session,
        query=query,
        contextualized_query=final_state.get("contextualized_query"),
        selected_nodes=final_state.get("selected_nodes", []),
        final_answer=final_state.get("final_answer", final_state.get("sintesis", "")),
        grounding_passed=final_state.get("grounding_passed", True),
        verified_citations=verified_cites,
        jurisprudencia_count=len(final_state.get("jurisprudencia_results", [])),
        analisis_estructurado_count=len(final_state.get("analisis_estructurado", [])),
        leyes_count=len(final_state.get("leyes_results", [])),
        node_durations={},
        errors=final_state.get("errors", []),
        execution_time_seconds=round(elapsed, 3)
    )

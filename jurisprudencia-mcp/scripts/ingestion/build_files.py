import os
from pathlib import Path

files = {}

# 1. src/api/__init__.py
files['src/api/__init__.py'] = '''"""
Módulo API de AFIRUIS.
Provee API REST y Streaming SSE para el Asistente Jurídico de Bolivia.
"""
'''

# 2. src/api/schemas.py
files['src/api/schemas.py'] = '''"""
Esquemas Pydantic para la API REST y Streaming SSE de AFIRUIS.
"""

from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from src.schemas import AnalisisFallo

class ChatRequest(BaseModel):
    """Solicitud de consulta jurídica al asistente AFIRUIS."""
    query: str = Field(..., min_length=1, description="Pregunta o caso jurídico planteado por el usuario.")
    session_id: Optional[str] = Field(default=None, description="Identificador de sesión (thread_id) para mantener memoria multi-turno.")
    materia: Optional[str] = Field(default=None, description="Filtro opcional de materia procesal (Civil, Penal, Social, Constitucional).")

class JurisprudenciaSearchRequest(BaseModel):
    """Solicitud de búsqueda directa de precedentes en PostgreSQL."""
    query: str = Field(..., min_length=1, description="Texto o figura jurídica a buscar en fallos del TSJ.")
    materia: Optional[str] = Field(default=None, description="Filtro opcional de materia.")
    limit: int = Field(default=5, ge=1, le=20, description="Cantidad máxima de resultados a retornar.")

class LeyesSearchRequest(BaseModel):
    """Solicitud de búsqueda directa de legislación en Lexivox."""
    query: str = Field(..., min_length=1, description="Término normativo o artículo a buscar.")
    top_k: int = Field(default=5, ge=1, le=15, description="Número de normas a recuperar.")

class VerifiedCitation(BaseModel):
    """Cita oficial auditada en el proceso de Grounding."""
    cita: str = Field(description="Identificador de la resolución o norma citada (ej. AS/0097/2020).")
    estado: str = Field(description="Estado de verificación (VERIFICADA / NO_ENCONTRADA).")
    link: Optional[str] = Field(default=None, description="Enlace oficial directo al fallo o portal normativo.")

class ChatResponse(BaseModel):
    """Respuesta completa y estructurada del asistente AFIRUIS."""
    session_id: str = Field(description="ID de la sesión utilizada.")
    query: str = Field(description="Consulta original recibida.")
    contextualized_query: Optional[str] = Field(default=None, description="Consulta contextualizada con memoria histórica.")
    selected_nodes: List[str] = Field(default_factory=list, description="Nodos del grafo ejecutados para resolver la consulta.")
    final_answer: str = Field(description="Dictamen o respuesta final emitida por AFIRUIS con grounding.")
    grounding_passed: bool = Field(description="Indica si todas las citas pasaron la auditoría determinística.")
    verified_citations: List[VerifiedCitation] = Field(default_factory=list, description="Lista de citas contrastadas y verificadas.")
    jurisprudencia_count: int = Field(default=0, description="Cantidad de precedentes TSJ recuperados.")
    analisis_estructurado_count: int = Field(default=0, description="Cantidad de fallos descompuestos dogmáticamente.")
    leyes_count: int = Field(default=0, description="Cantidad de normas Lexivox consultadas.")
    errors: List[str] = Field(default_factory=list, description="Advertencias o errores no bloqueantes.")
    execution_time_seconds: float = Field(description="Tiempo total de procesamiento en segundos.")

class HealthResponse(BaseModel):
    """Estado de salud y componentes del sistema AFIRUIS."""
    status: str = Field(default="ok", description="Estado general del servicio.")
    version: str = Field(default="1.0.0", description="Versión de la API.")
    llm_provider: str = Field(description="Proveedor de LLM configurado.")
    llm_model: str = Field(description="Modelo LLM activo.")
    embedding_model: str = Field(description="Modelo de embeddings activo.")
    database_connected: bool = Field(description="Indica si la base de datos PostgreSQL está accesible.")
    registered_nodes: List[str] = Field(description="Nodos registrados en el StateGraph.")
'''

# 3. src/api/stream_service.py
files['src/api/stream_service.py'] = '''"""
Servicio de orquestación y Streaming SSE para AFIRUIS.
Ejecuta el grafo de LangGraph emitiendo eventos de estado en vivo,
datos intermedios, análisis dogmático, dictamen y grounding.
"""

import asyncio
import json
import time
import uuid
from typing import AsyncGenerator, Dict, Any, List, Optional
from langchain_core.messages import HumanMessage

from src.graph import legal_assistant_app
from src.state import LegalGraphState
from src.schemas import AnalisisFallo
from src.api.schemas import ChatResponse, VerifiedCitation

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
    return f"event: {event_type}\\ndata: {payload}\\n\\n"

async def astream_afiruis_events(
    query: str,
    session_id: Optional[str] = None,
    materia: Optional[str] = None
) -> AsyncGenerator[str, None]:
    """
    Generador asíncrono SSE que emite el ciclo de vida completo de la consulta en AFIRUIS:
    1. 'session': Identificador de sesión y parámetros iniciales.
    2. 'status': Notificaciones en vivo del paso/nodo que se está ejecutando.
    3. 'context': Consulta reformulada con memoria multi-turno.
    4. 'routing': Array de nodos seleccionados para ejecución.
    5. 'data': Resultados intermedios (precedentes TSJ, análisis dogmático, leyes Lexivox).
    6. 'grounding': Resultado de la verificación determinística de citas.
    7. 'done': Dictamen final consolidado y métricas de ejecución.
    8. 'error': Reporte de fallas o excepciones.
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
        yield format_sse_event("status", {
            "node": "context_node",
            "message": NODE_DESCRIPTIONS["context_node"],
            "timestamp": time.time()
        })

        # Usar astream con stream_mode="updates" para capturar transiciones de cada nodo
        async for chunk in legal_assistant_app.astream(inputs, config=config, stream_mode="updates"):
            for node_name, node_output in chunk.items():
                if isinstance(node_output, dict):
                    for k, v in node_output.items():
                        if k in ["jurisprudencia_results", "analisis_estructurado", "leyes_results", "errors"]:
                            if isinstance(v, list):
                                accumulated[k].extend(v)
                        else:
                            accumulated[k] = v

                # Emitir actualización de estado
                desc = NODE_DESCRIPTIONS.get(node_name, f"Procesando nodo {node_name}...")
                yield format_sse_event("status", {
                    "node": node_name,
                    "message": desc,
                    "timestamp": time.time()
                })

                # Eventos semánticos según el nodo completado
                if node_name == "context_node":
                    ctx_query = node_output.get("contextualized_query", query)
                    accumulated["contextualized_query"] = ctx_query
                    yield format_sse_event("context", {
                        "original_query": query,
                        "contextualized_query": ctx_query
                    })

                elif node_name == "router_node":
                    selected = node_output.get("selected_nodes", [])
                    accumulated["selected_nodes"] = selected
                    yield format_sse_event("routing", {
                        "selected_nodes": selected
                    })

                elif node_name == "jurisprudencia_node":
                    results = node_output.get("jurisprudencia_results", [])
                    yield format_sse_event("data", {
                        "type": "jurisprudencia",
                        "count": len(results),
                        "items": results
                    })

                elif node_name == "estructuracion_jurisprudencia":
                    analisis_list = node_output.get("analisis_estructurado", [])
                    dumped = [
                        a.model_dump() if hasattr(a, "model_dump") else a
                        for a in analisis_list
                    ]
                    yield format_sse_event("data", {
                        "type": "analisis_estructurado",
                        "count": len(dumped),
                        "items": dumped
                    })

                elif node_name == "leyes_node":
                    leyes = node_output.get("leyes_results", [])
                    yield format_sse_event("data", {
                        "type": "leyes",
                        "count": len(leyes),
                        "items": leyes
                    })

                elif node_name == "sintesis_node":
                    sintesis = node_output.get("sintesis", "")
                    accumulated["sintesis"] = sintesis
                    yield format_sse_event("sintesis_preview", {
                        "preview": sintesis[:400] + ("..." if len(sintesis) > 400 else "")
                    })

                elif node_name == "grounding_check_node":
                    passed = node_output.get("grounding_passed", True)
                    citations = node_output.get("verified_citations", [])
                    final_ans = node_output.get("final_answer", "")
                    accumulated["grounding_passed"] = passed
                    accumulated["verified_citations"] = citations
                    accumulated["final_answer"] = final_ans
                    yield format_sse_event("grounding", {
                        "grounding_passed": passed,
                        "verified_citations": citations
                    })

                elif node_name == "conversacion_node":
                    final_ans = node_output.get("final_answer", "")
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
        errors=final_state.get("errors", []),
        execution_time_seconds=round(elapsed, 3)
    )
'''

# 4. src/api/routes.py
files['src/api/routes.py'] = '''"""
Definición de Rutas y Endpoints para la API REST y Streaming SSE de AFIRUIS.
"""

from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Query, HTTPException
from fastapi.responses import StreamingResponse

from src.config import LLM_PROVIDER, LLM_MODEL, EMBEDDING_MODEL
from src.tools.jurisprudencia_tool import buscar_jurisprudencia_hibrida, check_db_connection
from src.tools.leyes_tool import buscar_legislacion_lexivox
from src.api.schemas import (
    ChatRequest,
    ChatResponse,
    JurisprudenciaSearchRequest,
    LeyesSearchRequest,
    HealthResponse
)
from src.api.stream_service import astream_afiruis_events, run_afiruis_sync

router = APIRouter(prefix="/api/v1", tags=["AFIRUIS Legal API"])

@router.post(
    "/chat/stream",
    summary="Consultar AFIRUIS con Streaming SSE en vivo",
    description="Inicia el procesamiento multiagente de una consulta jurídica y emite eventos en tiempo real con SSE."
)
async def chat_stream_post(request: ChatRequest):
    return StreamingResponse(
        astream_afiruis_events(
            query=request.query,
            session_id=request.session_id,
            materia=request.materia
        ),
        media_type="text/event-stream"
    )

@router.get(
    "/chat/stream",
    summary="Consultar AFIRUIS con Streaming SSE (EventSource / GET)",
    description="Permite conectarse directamente mediante un cliente EventSource estándar de navegador."
)
async def chat_stream_get(
    query: str = Query(..., min_length=1, description="Consulta jurídica"),
    session_id: Optional[str] = Query(None, description="ID de sesión para memoria"),
    materia: Optional[str] = Query(None, description="Filtro opcional de materia")
):
    return StreamingResponse(
        astream_afiruis_events(
            query=query,
            session_id=session_id,
            materia=materia
        ),
        media_type="text/event-stream"
    )

@router.post(
    "/chat",
    response_model=ChatResponse,
    summary="Consultar AFIRUIS (Respuesta Síncrona JSON)",
    description="Procesa la consulta jurídica completa y retorna la respuesta estructurada en formato JSON."
)
async def chat_sync(request: ChatRequest):
    try:
        response = run_afiruis_sync(
            query=request.query,
            session_id=request.session_id,
            materia=request.materia
        )
        return response
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al procesar consulta: {str(e)}")

@router.post(
    "/jurisprudencia/search",
    summary="Búsqueda directa de jurisprudencia TSJ",
    description="Ejecuta la búsqueda híbrida (HNSW 1536d + BM25 RRF) directamente en PostgreSQL."
)
async def jurisprudencia_search(request: JurisprudenciaSearchRequest):
    try:
        results = buscar_jurisprudencia_hibrida.invoke({
            "query": request.query,
            "materia": request.materia,
            "limit": request.limit
        })
        return {"count": len(results), "results": results}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error en búsqueda jurisprudencial: {str(e)}")

@router.post(
    "/leyes/search",
    summary="Búsqueda directa de legislación en Lexivox",
    description="Ejecuta la búsqueda en tiempo real de leyes y códigos bolivianos en Lexivox."
)
async def leyes_search(request: LeyesSearchRequest):
    try:
        results = buscar_legislacion_lexivox.invoke({
            "query": request.query,
            "top_k": request.top_k
        })
        return {"count": len(results), "results": results}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error en búsqueda normativa: {str(e)}")

@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Estado de salud del sistema",
    description="Verifica la disponibilidad de PostgreSQL, configuración de LLMs y nodos del grafo."
)
async def health_check():
    db_ok = check_db_connection()
    nodes = [
        "context_node",
        "router_node",
        "conversacion_node",
        "jurisprudencia_node",
        "estructuracion_jurisprudencia",
        "leyes_node",
        "sintesis_node",
        "grounding_check_node"
    ]
    return HealthResponse(
        status="ok" if db_ok else "degraded",
        version="1.0.0",
        llm_provider=LLM_PROVIDER,
        llm_model=LLM_MODEL,
        embedding_model=EMBEDDING_MODEL,
        database_connected=db_ok,
        registered_nodes=nodes
    )
'''

# 5. src/api/app.py
files['src/api/app.py'] = '''"""
Instancia principal de la aplicación FastAPI para AFIRUIS.
"""

from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from src.api.routes import router

app = FastAPI(
    title="AFIRUIS Legal Assistant API",
    description="API REST y Streaming SSE para el Asistente Jurídico Inteligente de Bolivia (AFIRUIS).",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)

STATIC_DIR = Path(__file__).resolve().parent / "static"
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

@app.get("/", include_in_schema=False)
async def root():
    index_file = STATIC_DIR / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    return {"message": "AFIRUIS API activa. Visita /docs para documentación."}
'''

# 6. src/api/static/index.html
files['src/api/static/index.html'] = '''<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>AFIRUIS - Asistente Jurídico de Bolivia (Live SSE)</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <script src="https://cdn.jsdelivr.net/npm/marked/marked.min.js"></script>
    <style>
        .prose a { color: #3b82f6; text-decoration: underline; }
        .prose p { margin-bottom: 0.75rem; }
        .prose h1, .prose h2, .prose h3 { color: #f1f5f9; font-weight: 700; margin-top: 1rem; margin-bottom: 0.5rem; }
        .prose ul { list-style-type: disc; margin-left: 1.5rem; margin-bottom: 0.75rem; }
        .pulse-active { animation: pulse 1.5s cubic-bezier(0.4, 0, 0.6, 1) infinite; }
        @keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: .4; } }
    </style>
</head>
<body class="bg-slate-900 text-slate-100 min-h-screen flex flex-col font-sans">
    
    <header class="bg-slate-800/80 backdrop-blur border-b border-slate-700 sticky top-0 z-50">
        <div class="max-w-7xl mx-auto px-4 py-3 flex items-center justify-between">
            <div class="flex items-center space-x-3">
                <div class="w-10 h-10 rounded-xl bg-gradient-to-tr from-amber-500 to-indigo-600 flex items-center justify-center shadow-lg shadow-amber-500/20">
                    <i class="fa-solid fa-scale-balanced text-white text-lg"></i>
                </div>
                <div>
                    <h1 class="text-xl font-bold tracking-tight bg-gradient-to-r from-amber-400 via-amber-200 to-indigo-300 bg-clip-text text-transparent">
                        AFIRUIS
                    </h1>
                    <p class="text-xs text-slate-400">Asistente Jurídico Inteligente (Bolivia) • SSE Stream en Vivo</p>
                </div>
            </div>
            
            <div class="flex items-center space-x-3">
                <span id="session-badge" class="hidden sm:inline-flex items-center px-2.5 py-1 rounded-full text-xs font-mono bg-slate-700 text-slate-300 border border-slate-600">
                    <i class="fa-solid fa-fingerprint mr-1.5 text-amber-400"></i>
                    <span id="session-id-display">Sesión no iniciada</span>
                </span>
                <a href="/docs" target="_blank" class="text-xs px-3 py-1.5 bg-indigo-600/30 hover:bg-indigo-600/50 text-indigo-300 border border-indigo-500/30 rounded-lg transition">
                    <i class="fa-solid fa-book-open mr-1"></i> Swagger Docs
                </a>
            </div>
        </div>
    </header>

    <main class="flex-1 max-w-7xl w-full mx-auto p-4 grid grid-cols-1 lg:grid-cols-12 gap-6">
        
        <!-- Left Panel -->
        <div class="lg:col-span-4 flex flex-col space-y-4">
            
            <div class="bg-slate-800 border border-slate-700 rounded-2xl p-4 shadow-xl">
                <h2 class="text-sm font-semibold text-slate-300 mb-3 flex items-center">
                    <i class="fa-solid fa-gavel text-amber-400 mr-2"></i> Consulta Jurídica
                </h2>
                
                <form id="chat-form" class="space-y-3">
                    <div>
                        <label class="text-xs font-medium text-slate-400">Pregunta o Caso Legal:</label>
                        <textarea id="query-input" rows="3" required
                            class="w-full mt-1 px-3 py-2 bg-slate-900 border border-slate-700 rounded-xl text-sm text-slate-200 placeholder-slate-500 focus:outline-none focus:border-amber-500 focus:ring-1 focus:ring-amber-500 transition"
                            placeholder="Ej: ¿Cuáles son los requisitos de validez del contrato de anticresis en Bolivia?"></textarea>
                    </div>
                    
                    <div class="grid grid-cols-2 gap-2">
                        <div>
                            <label class="text-xs font-medium text-slate-400">Materia Procesal:</label>
                            <select id="materia-select" class="w-full mt-1 px-2.5 py-1.5 bg-slate-900 border border-slate-700 rounded-lg text-xs text-slate-300 focus:outline-none focus:border-amber-500">
                                <option value="">Auto-detectar</option>
                                <option value="Civil">Civil</option>
                                <option value="Penal">Penal</option>
                                <option value="Social">Social / Laboral</option>
                                <option value="Constitucional">Constitucional</option>
                            </select>
                        </div>
                        <div>
                            <label class="text-xs font-medium text-slate-400">Acción de Memoria:</label>
                            <button type="button" id="reset-session-btn" class="w-full mt-1 px-2.5 py-1.5 bg-slate-700 hover:bg-slate-600 text-slate-300 rounded-lg text-xs transition flex items-center justify-center">
                                <i class="fa-solid fa-rotate mr-1"></i> Nueva Sesión
                            </button>
                        </div>
                    </div>
                    
                    <button type="submit" id="submit-btn" class="w-full py-2.5 bg-gradient-to-r from-amber-500 to-amber-600 hover:from-amber-600 hover:to-amber-700 text-slate-950 font-bold rounded-xl text-sm shadow-lg shadow-amber-500/20 transition flex items-center justify-center space-x-2">
                        <i class="fa-solid fa-paper-plane"></i>
                        <span>Enviar con Streaming SSE</span>
                    </button>
                </form>
            </div>
            
            <!-- Live State Timeline -->
            <div class="bg-slate-800 border border-slate-700 rounded-2xl p-4 shadow-xl flex-1 flex flex-col">
                <h2 class="text-sm font-semibold text-slate-300 mb-3 flex items-center justify-between">
                    <span class="flex items-center"><i class="fa-solid fa-diagram-project text-indigo-400 mr-2"></i> Flujo del Grafo en Vivo</span>
                    <span id="exec-timer" class="text-xs font-mono text-slate-400">0.0s</span>
                </h2>
                
                <div id="nodes-stepper" class="space-y-2.5 flex-1 overflow-y-auto pr-1">
                    <div id="step-context_node" class="flex items-center space-x-3 p-2 rounded-xl bg-slate-900/50 border border-slate-700/50 transition">
                        <div class="step-icon w-6 h-6 rounded-full bg-slate-700 text-slate-400 flex items-center justify-center text-xs"><i class="fa-solid fa-brain"></i></div>
                        <div class="flex-1 text-xs"><div class="font-medium text-slate-300">1. Contexto & Memoria</div><div class="step-desc text-[11px] text-slate-500">Pendiente</div></div>
                    </div>
                    <div id="step-router_node" class="flex items-center space-x-3 p-2 rounded-xl bg-slate-900/50 border border-slate-700/50 transition">
                        <div class="step-icon w-6 h-6 rounded-full bg-slate-700 text-slate-400 flex items-center justify-center text-xs"><i class="fa-solid fa-route"></i></div>
                        <div class="flex-1 text-xs"><div class="font-medium text-slate-300">2. Enrutador Híbrido</div><div class="step-desc text-[11px] text-slate-500">Pendiente</div></div>
                    </div>
                    <div id="step-jurisprudencia_node" class="flex items-center space-x-3 p-2 rounded-xl bg-slate-900/50 border border-slate-700/50 transition">
                        <div class="step-icon w-6 h-6 rounded-full bg-slate-700 text-slate-400 flex items-center justify-center text-xs"><i class="fa-solid fa-landmark"></i></div>
                        <div class="flex-1 text-xs"><div class="font-medium text-slate-300">3. Búsqueda TSJ (PostgreSQL)</div><div class="step-desc text-[11px] text-slate-500">Pendiente</div></div>
                    </div>
                    <div id="step-estructuracion_jurisprudencia" class="flex items-center space-x-3 p-2 rounded-xl bg-slate-900/50 border border-slate-700/50 transition">
                        <div class="step-icon w-6 h-6 rounded-full bg-slate-700 text-slate-400 flex items-center justify-center text-xs"><i class="fa-solid fa-cube"></i></div>
                        <div class="flex-1 text-xs"><div class="font-medium text-slate-300">4. Análisis Dogmático Fallos</div><div class="step-desc text-[11px] text-slate-500">Pendiente</div></div>
                    </div>
                    <div id="step-leyes_node" class="flex items-center space-x-3 p-2 rounded-xl bg-slate-900/50 border border-slate-700/50 transition">
                        <div class="step-icon w-6 h-6 rounded-full bg-slate-700 text-slate-400 flex items-center justify-center text-xs"><i class="fa-solid fa-scroll"></i></div>
                        <div class="flex-1 text-xs"><div class="font-medium text-slate-300">5. Legislación (Lexivox)</div><div class="step-desc text-[11px] text-slate-500">Pendiente</div></div>
                    </div>
                    <div id="step-sintesis_node" class="flex items-center space-x-3 p-2 rounded-xl bg-slate-900/50 border border-slate-700/50 transition">
                        <div class="step-icon w-6 h-6 rounded-full bg-slate-700 text-slate-400 flex items-center justify-center text-xs"><i class="fa-solid fa-pen-nib"></i></div>
                        <div class="flex-1 text-xs"><div class="font-medium text-slate-300">6. Síntesis & Dictamen Legal</div><div class="step-desc text-[11px] text-slate-500">Pendiente</div></div>
                    </div>
                    <div id="step-grounding_check_node" class="flex items-center space-x-3 p-2 rounded-xl bg-slate-900/50 border border-slate-700/50 transition">
                        <div class="step-icon w-6 h-6 rounded-full bg-slate-700 text-slate-400 flex items-center justify-center text-xs"><i class="fa-solid fa-shield-halved"></i></div>
                        <div class="flex-1 text-xs"><div class="font-medium text-slate-300">7. Grounding Determinístico</div><div class="step-desc text-[11px] text-slate-500">Pendiente</div></div>
                    </div>
                </div>
            </div>
            
        </div>
        
        <!-- Right Panel -->
        <div class="lg:col-span-8 flex flex-col space-y-4">
            
            <div id="live-status-banner" class="hidden bg-indigo-950/60 border border-indigo-500/40 rounded-2xl p-3 flex items-center justify-between text-xs">
                <div class="flex items-center space-x-2 text-indigo-200">
                    <span class="w-2.5 h-2.5 rounded-full bg-indigo-400 pulse-active"></span>
                    <span id="live-status-text" class="font-medium">Iniciando procesamiento...</span>
                </div>
                <div id="contextualized-query-tag" class="hidden text-amber-300 font-mono text-[11px] bg-amber-950/50 px-2 py-0.5 rounded border border-amber-500/30"></div>
            </div>
            
            <div id="data-preview-container" class="hidden bg-slate-800 border border-slate-700 rounded-2xl p-4 shadow-xl">
                <div class="flex items-center justify-between border-b border-slate-700 pb-2 mb-3">
                    <h3 class="text-xs font-bold uppercase tracking-wider text-slate-400 flex items-center">
                        <i class="fa-solid fa-database text-amber-400 mr-2"></i> Fuentes y Precedentes Recuperados en Vivo
                    </h3>
                    <div class="flex space-x-2 text-xs" id="data-counts-badges">
                        <span id="badge-tsj" class="px-2 py-0.5 rounded bg-slate-700 text-slate-300">TSJ: 0</span>
                        <span id="badge-analisis" class="px-2 py-0.5 rounded bg-slate-700 text-slate-300">Dogmático: 0</span>
                        <span id="badge-lexivox" class="px-2 py-0.5 rounded bg-slate-700 text-slate-300">Leyes: 0</span>
                    </div>
                </div>
                <div id="data-items-list" class="space-y-2 max-h-48 overflow-y-auto pr-1 text-xs"></div>
            </div>
            
            <div class="bg-slate-800 border border-slate-700 rounded-2xl p-6 shadow-xl flex-1 flex flex-col">
                <div class="flex items-center justify-between border-b border-slate-700 pb-3 mb-4">
                    <h2 class="text-base font-bold text-slate-200 flex items-center">
                        <i class="fa-solid fa-scale-unbalanced-flip text-amber-400 mr-2"></i> Dictamen Jurídico AFIRUIS
                    </h2>
                    <div id="grounding-badge-container" class="hidden">
                        <span id="grounding-badge" class="px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 flex items-center">
                            <i class="fa-solid fa-check-circle mr-1"></i> Grounding Verificado
                        </span>
                    </div>
                </div>
                
                <div id="answer-content" class="flex-1 overflow-y-auto text-slate-300 text-sm leading-relaxed space-y-3 prose max-w-none">
                    <div class="text-center py-16 text-slate-500">
                        <i class="fa-solid fa-comments text-4xl mb-3 opacity-40"></i>
                        <p class="text-sm">Realiza una consulta para ver la ejecución del grafo y el dictamen jurídico en vivo.</p>
                    </div>
                </div>
            </div>
            
        </div>
        
    </main>

    <footer class="bg-slate-900 border-t border-slate-800 py-3 text-center text-xs text-slate-500">
        AFIRUIS • Sistema Multiagente de Jurisprudencia y Legislación Boliviana • TSJ + Lexivox
    </footer>

    <script>
        let currentSessionId = "session_" + Math.random().toString(36).substring(2, 10);
        document.getElementById('session-id-display').textContent = currentSessionId;
        let timerInterval = null;
        let startTime = 0;

        document.getElementById('reset-session-btn').addEventListener('click', () => {
            currentSessionId = "session_" + Math.random().toString(36).substring(2, 10);
            document.getElementById('session-id-display').textContent = currentSessionId;
            resetUI();
        });

        function resetUI() {
            document.querySelectorAll('#nodes-stepper > div').forEach(el => {
                el.className = 'flex items-center space-x-3 p-2 rounded-xl bg-slate-900/50 border border-slate-700/50 transition';
                el.querySelector('.step-icon').className = 'step-icon w-6 h-6 rounded-full bg-slate-700 text-slate-400 flex items-center justify-center text-xs';
                el.querySelector('.step-desc').textContent = 'Pendiente';
            });
            document.getElementById('live-status-banner').classList.add('hidden');
            document.getElementById('data-preview-container').classList.add('hidden');
            document.getElementById('data-items-list').innerHTML = '';
            document.getElementById('grounding-badge-container').classList.add('hidden');
            document.getElementById('contextualized-query-tag').classList.add('hidden');
        }

        function updateNodeStep(nodeName, state, desc) {
            const stepId = 'step-' + nodeName;
            const el = document.getElementById(stepId);
            if (!el) return;
            const icon = el.querySelector('.step-icon');
            const descEl = el.querySelector('.step-desc');
            
            if (state === 'running') {
                el.className = 'flex items-center space-x-3 p-2 rounded-xl bg-indigo-950/40 border border-indigo-500/50 transition';
                icon.className = 'step-icon w-6 h-6 rounded-full bg-indigo-600 text-white flex items-center justify-center text-xs pulse-active';
                descEl.textContent = desc || 'En ejecución...';
                descEl.className = 'step-desc text-[11px] text-indigo-300';
            } else if (state === 'done') {
                el.className = 'flex items-center space-x-3 p-2 rounded-xl bg-emerald-950/30 border border-emerald-500/40 transition';
                icon.className = 'step-icon w-6 h-6 rounded-full bg-emerald-600 text-white flex items-center justify-center text-xs';
                descEl.textContent = desc || 'Completado';
                descEl.className = 'step-desc text-[11px] text-emerald-400';
            }
        }

        document.getElementById('chat-form').addEventListener('submit', async (e) => {
            e.preventDefault();
            const query = document.getElementById('query-input').value.trim();
            const materia = document.getElementById('materia-select').value;
            if (!query) return;

            resetUI();
            const submitBtn = document.getElementById('submit-btn');
            submitBtn.disabled = true;
            submitBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i><span>Procesando...</span>';

            const statusBanner = document.getElementById('live-status-banner');
            const statusText = document.getElementById('live-status-text');
            const answerDiv = document.getElementById('answer-content');
            
            statusBanner.classList.remove('hidden');
            statusText.textContent = "Conectando al stream SSE...";
            answerDiv.innerHTML = '<div class="flex items-center space-x-2 text-amber-400 py-8"><i class="fa-solid fa-spinner fa-spin text-lg"></i><span>Consultando a AFIRUIS...</span></div>';

            startTime = Date.now();
            timerInterval = setInterval(() => {
                const s = ((Date.now() - startTime) / 1000).toFixed(1);
                document.getElementById('exec-timer').textContent = s + 's';
            }, 100);

            try {
                const response = await fetch('/api/v1/chat/stream', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        query: query,
                        session_id: currentSessionId,
                        materia: materia || null
                    })
                });

                const reader = response.body.getReader();
                const decoder = new TextDecoder('utf-8');
                let buffer = '';

                while (true) {
                    const { done, value } = await reader.read();
                    if (done) break;
                    
                    buffer += decoder.decode(value, { stream: true });
                    const events = buffer.split('\\n\\n');
                    buffer = events.pop();

                    for (const eventBlock of events) {
                        if (!eventBlock.trim()) continue;
                        let eventType = 'message';
                        let eventData = '';
                        const lines = eventBlock.split('\\n');
                        for (const line of lines) {
                            if (line.startsWith('event: ')) {
                                eventType = line.substring(7).trim();
                            } else if (line.startsWith('data: ')) {
                                eventData = line.substring(6).trim();
                            }
                        }
                        handleSSEEvent(eventType, eventData);
                    }
                }
            } catch (err) {
                console.error("Error en SSE:", err);
                statusText.textContent = "Error de conexión: " + err.message;
            } finally {
                clearInterval(timerInterval);
                submitBtn.disabled = false;
                submitBtn.innerHTML = '<i class="fa-solid fa-paper-plane"></i><span>Enviar con Streaming SSE</span>';
            }
        });

        let tsjCount = 0;
        let analisisCount = 0;
        let leyesCount = 0;

        function handleSSEEvent(type, rawData) {
            let data = {};
            try {
                data = JSON.parse(rawData);
            } catch (e) {
                data = rawData;
            }

            if (type === 'session') {
                currentSessionId = data.session_id;
                document.getElementById('session-id-display').textContent = currentSessionId;
            } else if (type === 'status') {
                document.getElementById('live-status-text').textContent = data.message;
                updateNodeStep(data.node, 'running', data.message);
            } else if (type === 'context') {
                updateNodeStep('context_node', 'done', 'Consulta contextualizada');
                if (data.contextualized_query && data.contextualized_query !== data.original_query) {
                    const tag = document.getElementById('contextualized-query-tag');
                    tag.textContent = '💡 ' + data.contextualized_query;
                    tag.classList.remove('hidden');
                }
            } else if (type === 'routing') {
                updateNodeStep('router_node', 'done', 'Nodos: ' + data.selected_nodes.join(', '));
            } else if (type === 'data') {
                document.getElementById('data-preview-container').classList.remove('hidden');
                const list = document.getElementById('data-items-list');
                
                if (data.type === 'jurisprudencia') {
                    updateNodeStep('jurisprudencia_node', 'done', `${data.count} precedentes TSJ`);
                    tsjCount = data.count;
                    document.getElementById('badge-tsj').textContent = `TSJ: ${tsjCount}`;
                    data.items.forEach(item => {
                        list.innerHTML += `<div class="p-2 rounded bg-slate-900 border border-slate-700/60"><span class="font-bold text-amber-400">${item.nro_resolucion || 'Fallo'}</span> - <span class="text-slate-400">${(item.texto || item.sintesis || '').substring(0, 120)}...</span></div>`;
                    });
                } else if (data.type === 'analisis_estructurado') {
                    updateNodeStep('estructuracion_jurisprudencia', 'done', `${data.count} fallos estructurados`);
                    analisisCount = data.count;
                    document.getElementById('badge-analisis').textContent = `Dogmático: ${analisisCount}`;
                    data.items.forEach(item => {
                        list.innerHTML += `<div class="p-2 rounded bg-slate-900 border border-indigo-500/40"><span class="font-bold text-indigo-300">⚖️ ${item.tipo_numero_resolucion}</span>: <span class="text-slate-300">${item.tesis_juridica_central || ''}</span></div>`;
                    });
                } else if (data.type === 'leyes') {
                    updateNodeStep('leyes_node', 'done', `${data.count} normas Lexivox`);
                    leyesCount = data.count;
                    document.getElementById('badge-lexivox').textContent = `Leyes: ${leyesCount}`;
                    data.items.forEach(item => {
                        list.innerHTML += `<div class="p-2 rounded bg-slate-900 border border-slate-700/60"><span class="font-bold text-blue-400">📜 ${item.titulo || item.norma}</span></div>`;
                    });
                }
            } else if (type === 'grounding') {
                updateNodeStep('grounding_check_node', 'done', data.grounding_passed ? 'Citas verificadas' : 'Advertencia de citas');
                document.getElementById('grounding-badge-container').classList.remove('hidden');
                const badge = document.getElementById('grounding-badge');
                if (data.grounding_passed) {
                    badge.className = 'px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 flex items-center';
                    badge.innerHTML = '<i class="fa-solid fa-check-circle mr-1"></i> Grounding Verificado (' + (data.verified_citations ? data.verified_citations.length : 0) + ' citas)';
                } else {
                    badge.className = 'px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-500/20 text-amber-300 border border-amber-500/30 flex items-center';
                    badge.innerHTML = '<i class="fa-solid fa-triangle-exclamation mr-1"></i> Grounding con Advertencias';
                }
            } else if (type === 'done') {
                updateNodeStep('sintesis_node', 'done', 'Dictamen generado');
                document.getElementById('live-status-text').textContent = '✅ Proceso finalizado en ' + data.execution_time_seconds + 's';
                document.getElementById('answer-content').innerHTML = marked.parse(data.final_answer);
            } else if (type === 'error') {
                document.getElementById('live-status-text').textContent = '❌ Error: ' + data.message;
                document.getElementById('answer-content').innerHTML = `<div class="p-4 bg-red-900/30 border border-red-500 rounded-xl text-red-300">${data.message}</div>`;
            }
        }
    </script>
</body>
</html>
'''

# 7. scripts/run_api.py
files['scripts/run_api.py'] = '''#!/usr/bin/env python3
"""
Script de lanzamiento del servidor FastAPI de AFIRUIS.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import uvicorn

if __name__ == "__main__":
    print("=" * 80)
    print("[+] INICIANDO AFIRUIS API SERVER (FastAPI + Server-Sent Events SSE)")
    print("=" * 80)
    print("  * Servidor Web & UI:     http://localhost:8000")
    print("  * Documentación Swagger: http://localhost:8000/docs")
    print("  * Documentación ReDoc:   http://localhost:8000/redoc")
    print("  * Endpoint SSE Stream:   POST/GET /api/v1/chat/stream")
    print("=" * 80 + "\\n")
    
    uvicorn.run("src.api.app:app", host="0.0.0.0", port=8000, reload=False)
'''

for rel_path, content in files.items():
    p = Path(rel_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, 'w', encoding='utf-8') as f:
        f.write(content.strip() + '\n')
    print(f"Created: {rel_path}")

print("All API files created successfully!")

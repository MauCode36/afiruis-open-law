"""
Definición de Rutas y Endpoints para la API REST y Streaming SSE de AFIRUIS.
"""

from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi import Path as FastPath
from fastapi.responses import HTMLResponse, StreamingResponse

from src.api.schemas import (
    ChatRequest,
    ChatResponse,
    HealthResponse,
    JurisprudenciaContenidoRequest,
    JurisprudenciaContenidoResponse,
    JurisprudenciaSearchRequest,
    LeyesSearchRequest,
)
from src.api.stream_service import astream_afiruis_events, run_afiruis_sync
from src.config import EMBEDDING_MODEL, LLM_MODEL, LLM_PROVIDER
from src.tools.jurisprudencia_renderer import extraer_resolucion_completa, render_resolucion_html_view
from src.tools.jurisprudencia_tool import buscar_jurisprudencia_hibrida, check_db_connection
from src.tools.leyes_tool import buscar_legislacion_lexivox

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

@router.get(
    "/jurisprudencia/contenido/{identificador:path}",
    response_model=JurisprudenciaContenidoResponse,
    summary="Extraer contenido HTML / Texto plano de Jurisprudencia por ID o Auto Supremo",
    description="Recupera el JSON original de la jurisprudencia por su ID o número de Auto Supremo, devolviendo el fragmento HTML limpio y estructurado para renderizado."
)
async def obtener_contenido_jurisprudencia(
    identificador: str = FastPath(..., description="ID numérico o número de Auto Supremo (ej. '1', '59343', 'AS/0355/2020')")
):
    """Extrae el contenido y HTML normalizado de una resolución judicial."""
    data = extraer_resolucion_completa(identificador)
    if not data:
        raise HTTPException(status_code=404, detail=f"No se encontró la resolución con identificador: {identificador}")
    return data

@router.post(
    "/jurisprudencia/contenido",
    response_model=JurisprudenciaContenidoResponse,
    summary="Extraer contenido HTML / Texto plano de Jurisprudencia (POST)",
    description="Recupera el JSON de la jurisprudencia devolviendo el fragmento HTML normalizado y metadatos."
)
async def obtener_contenido_jurisprudencia_post(request: JurisprudenciaContenidoRequest):
    """Extrae el contenido y HTML normalizado vía POST."""
    data = extraer_resolucion_completa(request.identificador)
    if not data:
        raise HTTPException(status_code=404, detail=f"No se encontró la resolución con identificador: {request.identificador}")
    return data

@router.get(
    "/jurisprudencia/render",
    response_class=HTMLResponse,
    summary="Renderizado HTML vía Query Param",
    description="Permite renderizar una resolución pasando el ID o Auto Supremo como query parameter (ej. ?id=AS/0558/2020)."
)
async def renderizar_resolucion_query(
    id: str = Query(..., description="ID numérico o número de Auto Supremo (ej. 'AS/0558/2020')"),
    sala: Optional[str] = Query(None, description="Filtro opcional de sala para desambiguar homónimos (ej. 'Social', 'Civil')"),
    materia: Optional[str] = Query(None, description="Filtro opcional de materia")
):
    """Renderizado HTML con parámetro query y soporte de desambiguación."""
    data = extraer_resolucion_completa(id, sala=sala, materia=materia)
    if not data:
        raise HTTPException(status_code=404, detail=f"No se encontró la resolución judicial: {id}")
    html_page = render_resolucion_html_view(data)
    return HTMLResponse(content=html_page, status_code=200)

@router.get(
    "/jurisprudencia/render/{identificador:path}",
    response_class=HTMLResponse,
    summary="Renderizado HTML completo y estilizado de la resolución",
    description="Genera y sirve una vista HTML visualmente atractiva con metadatos, fichas doctrinales y el cuerpo íntegro de la resolución."
)
async def renderizar_resolucion_html(
    identificador: str = FastPath(..., description="ID numérico o número de Auto Supremo (ej. '1', '32424', 'AS/0558/2020')"),
    sala: Optional[str] = Query(None, description="Filtro opcional de sala para desambiguar homónimos"),
    materia: Optional[str] = Query(None, description="Filtro opcional de materia")
):
    """Retorna una página HTML completa lista para iframe, modal o visualización directa."""
    data = extraer_resolucion_completa(identificador, sala=sala, materia=materia)
    if not data:
        raise HTTPException(status_code=404, detail=f"No se encontró la resolución judicial: {identificador}")

    html_page = render_resolucion_html_view(data)
    return HTMLResponse(content=html_page, status_code=200)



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

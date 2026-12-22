"""
Nodo de Estructuración de Jurisprudencia: Transforma de forma concurrente (asyncio.gather)
cada resolución y ficha cruda recuperada en un análisis dogmático estructurado (AnalisisFallo).
"""

import asyncio
import concurrent.futures
import json
from typing import Any, Dict, List, Optional, Tuple

from langchain_core.messages import HumanMessage, SystemMessage

from src.config import get_llm, get_structured_llm
from src.prompts import AFIRUIS_ESTRUCTURACION_PROMPT
from src.schemas import AnalisisFallo
from src.state import LegalGraphState


async def _estructurar_un_fallo(
    fallo_raw: Dict[str, Any],
    structured_llm: Any
) -> Tuple[Optional[AnalisisFallo], Optional[str]]:
    """
    Procesa un único fallo o ficha jurisprudencial con el LLM estructurado.
    Retorna una tupla (AnalisisFallo, error_str).
    """
    nro_res = fallo_raw.get("nro_resolucion") or fallo_raw.get("resolucion_id") or "Desconocido"

    try:
        texto_serializado = json.dumps(fallo_raw, indent=2, ensure_ascii=False)
        messages = [
            SystemMessage(content=AFIRUIS_ESTRUCTURACION_PROMPT),
            HumanMessage(
                content=(
                    f"Analiza y descompón dogmáticamente el siguiente fallo judicial (Nro. {nro_res}):\n\n"
                    f"{texto_serializado}"
                )
            )
        ]

        resultado: AnalisisFallo = await structured_llm.ainvoke(messages)

        # Garantizar trazabilidad al número de resolución original si no vino explicitado
        if not resultado.nro_resolucion_fuente or resultado.nro_resolucion_fuente == "Desconocido":
            resultado.nro_resolucion_fuente = str(nro_res)

        # Preservar metadatos doctrinales del registro de origen si no los capturó el LLM
        if not resultado.tipo_jurisprudencia and fallo_raw.get("tipo_jurisprudencia"):
            resultado.tipo_jurisprudencia = fallo_raw.get("tipo_jurisprudencia")
        if not resultado.restrictor and fallo_raw.get("restrictor"):
            resultado.restrictor = fallo_raw.get("restrictor")
        if not resultado.link_oficial and fallo_raw.get("link_oficial"):
            resultado.link_oficial = fallo_raw.get("link_oficial")

        # Si la conciliación fáctica detectó discrepancia entre la máxima sumaria y los hechos reales,
        # asegurar que ratio_decidendi.argumento plasme la regla sustantiva reconciliada (verdad material)
        if resultado.conciliacion_factica and resultado.conciliacion_factica.hay_discrepancia:
            if resultado.conciliacion_factica.matiz_reconciliacion:
                resultado.ratio_decidendi.argumento = resultado.conciliacion_factica.matiz_reconciliacion

        return resultado, None
    except Exception as e:
        error_msg = f"EstructuracionJurisprudencia warning en {nro_res}: {str(e)}"
        return None, error_msg

async def _estructurar_jurisprudencia_async(state: LegalGraphState) -> Dict[str, Any]:
    """
    Función asíncrona interna que orquesta asyncio.gather para procesar
    todos los fallos de forma concurrente con structured output.
    """
    juris_results = state.get("jurisprudencia_results", [])

    # Si no hay resultados crudos, retornar lista vacía sin llamar al LLM
    if not juris_results:
        return {"analisis_estructurado": []}

    llm = get_llm(temperature=0.0, node_name="estructuracion_jurisprudencia")
    structured_llm = get_structured_llm(llm, AnalisisFallo)

    # Procesar concurrentemente todos los fallos con asyncio.gather
    tasks = [_estructurar_un_fallo(fallo, structured_llm) for fallo in juris_results]
    processed_results = await asyncio.gather(*tasks)

    analisis_estructurado: List[AnalisisFallo] = []
    errors: List[str] = []

    for analisis, err in processed_results:
        if analisis is not None:
            analisis_estructurado.append(analisis)
        if err is not None:
            errors.append(err)

    response: Dict[str, Any] = {"analisis_estructurado": analisis_estructurado}
    if errors:
        response["errors"] = errors

    return response

def estructuracion_jurisprudencia_node(state: LegalGraphState) -> Dict[str, Any]:
    """
    Punto de entrada del nodo compatible con la invocación de LangGraph.
    Ejecuta el procesamiento paralelo con asyncio.gather.
    """
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            with concurrent.futures.ThreadPoolExecutor() as pool:
                return pool.submit(asyncio.run, _estructurar_jurisprudencia_async(state)).result()
        else:
            return loop.run_until_complete(_estructurar_jurisprudencia_async(state))
    except RuntimeError:
        return asyncio.run(_estructurar_jurisprudencia_async(state))

"""
Nodo Agente de Legislación: Utiliza Búsqueda Híbrida Local en PostgreSQL (HNSW + BM25)
sobre los Códigos y Leyes Madre de Bolivia con Checklist Procesal por Materia, Tool Calling y fallback web en Lexivox.
"""

import json
from typing import Any, Dict, List

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from src.config import get_llm
from src.prompts import AFIRUIS_LEYES_PROMPT, MATERIA_TAXONOMY_CHECKLIST
from src.state import LegalGraphState
from src.tools.leyes_tool import (
    buscar_legislacion_lexivox,
    buscar_legislacion_local_hibrida,
    extraer_contenido_norma_lexivox,
    obtener_articulo_exacto,
)


class LeyesQueryPlan(BaseModel):
    """Plan de descomposición en sub-búsquedas jurídicas para legislación boliviana."""
    sub_queries: List[str] = Field(
        description=(
            "Lista de 1 a 2 consultas de búsqueda normativa precisas y concisas. "
            "Debe incluir la figura sustantiva y la norma procesal/procedimental aplicable."
        )
    )

LEYES_EXPANSION_PROMPT = f"""Eres el especialista en búsqueda normativa de AFIRUIS (Bolivia).
Tu objetivo es descomponer la consulta jurídica del usuario en 1 a 2 términos de búsqueda precisos para encontrar los artículos de ley exactos en la legislación boliviana (CPE, Códigos y Decretos Supremos).

{MATERIA_TAXONOMY_CHECKLIST}

REGLAS DE BÚSQUEDA:
1. Formula búsquedas concisas combinando el cuerpo normativo y la institución jurídica (ej. "Codigo Civil usucapion decenal extraordinaria", "Codigo Civil anticresis requisitos registro", "LGT despido indirecto falta de pago", "CPT carga de la prueba trabajador").
2. Evita redundancias o frases largas.
"""

def leyes_node(state: LegalGraphState) -> Dict[str, Any]:
    """
    Ejecuta el agente de legislación combinando búsqueda local en PostgreSQL (ultrarrápida)
    con Tool Calling y fallback web en Lexivox si se requiere normativa complementaria.
    """
    active_query = state.get("contextualized_query") or state.get("query", "")
    materia = state.get("materia_filter", None)
    llm = get_llm(temperature=0.0, node_name="leyes_node")

    # 1. Búsqueda Local Directa en PostgreSQL (Ultrarrápida: ~15 ms)
    base_results = []
    seen_articles = set()

    local_search_payload = {
        "query": active_query,
        "limit": 4
    }
    if materia:
        local_search_payload["materia"] = materia

    local_res = buscar_legislacion_local_hibrida.invoke(local_search_payload)

    for r in local_res:
        art_key = f"{r.get('norma')}_{r.get('numero_articulo')}"
        if art_key not in seen_articles:
            seen_articles.add(art_key)
            base_results.append(r)

    # 2. Si la búsqueda directa local trajo 3 o más artículos relevantes, evaluamos si Tool Calling es necesario
    tools = [
        buscar_legislacion_local_hibrida,
        obtener_articulo_exacto,
        buscar_legislacion_lexivox,
        extraer_contenido_norma_lexivox
    ]
    llm_with_tools = llm.bind_tools(tools)

    messages = [
        SystemMessage(content=AFIRUIS_LEYES_PROMPT),
        HumanMessage(content=(
            f"Consulta jurídica del usuario: {active_query}\n"
            f"Materia identificada: {materia or 'General'}\n"
            f"Artículos de ley recuperados en la base local: {json.dumps(base_results, ensure_ascii=False)}"
        ))
    ]

    try:
        response = llm_with_tools.invoke(messages)
        if response.tool_calls:
            for tc in response.tool_calls:
                t_name = tc["name"]
                t_args = tc["args"]

                if t_name == "obtener_articulo_exacto":
                    art_data = obtener_articulo_exacto.invoke(t_args)
                    if "error" not in art_data:
                        cod = art_data.get("codigo_norma")
                        num = art_data.get("numero_articulo")
                        art_key = f"{cod}_{num}"
                        if art_key not in seen_articles:
                            seen_articles.add(art_key)

                            extracto_txt = art_data.get("contenido_texto", "")
                            if art_data.get("nota_vigencia"):
                                extracto_txt = f"[NOTA DE VIGENCIA]: {art_data.get('nota_vigencia')}\n\n{extracto_txt}"

                            tag = ""
                            est = art_data.get("estado_vigencia", "VIGENTE")
                            if est == "INCONSTITUCIONAL":
                                tag = " [EXPULSADO - INCONSTITUCIONAL]"
                            elif est in ["DEROGADO_EXPRESO", "DEROGADO_TACITO"]:
                                tag = " [DEROGADO]"
                            elif est == "MODIFICADO" and art_data.get("modificado_por"):
                                tag = f" [MODIFICADO - {art_data.get('modificado_por')}]"

                            base_results.append({
                                "titulo": f"{cod} Art. {num} ({art_data.get('titulo_articulo', '')}){tag}",
                                "norma": cod,
                                "numero_articulo": num,
                                "epigrafe": art_data.get("titulo_articulo", ""),
                                "jerarquia": art_data.get("jerarquia_texto", ""),
                                "estado_vigencia": est,
                                "modificado_por": art_data.get("modificado_por", ""),
                                "nota_vigencia": art_data.get("nota_vigencia", ""),
                                "extracto": extracto_txt,
                                "url": art_data.get("url_oficial", "https://www.lexivox.org"),
                                "fuente": "Legislación Local Oficial (PostgreSQL)"
                            })
                elif t_name == "buscar_legislacion_local_hibrida":
                    if materia and "materia" not in t_args:
                        t_args["materia"] = materia
                    more_local = buscar_legislacion_local_hibrida.invoke(t_args)
                    for r in more_local:
                        art_key = f"{r.get('norma')}_{r.get('numero_articulo')}"
                        if art_key not in seen_articles:
                            seen_articles.add(art_key)
                            base_results.append(r)
                elif t_name == "buscar_legislacion_lexivox":
                    web_res = buscar_legislacion_lexivox.invoke(t_args)
                    for r in web_res:
                        u = r.get("url")
                        if u and u not in [x.get("url") for x in base_results]:
                            base_results.append(r)
                elif t_name == "extraer_contenido_norma_lexivox":
                    norma_data = extraer_contenido_norma_lexivox.invoke(t_args)
                    if "error" not in norma_data:
                        base_results.append({
                            "titulo": norma_data.get("titulo"),
                            "norma": norma_data.get("titulo"),
                            "extracto": norma_data.get("texto_normativo"),
                            "url": norma_data.get("url"),
                            "fuente": "Lexivox (Contenido Completo)"
                        })
    except Exception as e:
        return {
            "leyes_results": base_results,
            "errors": [f"LeyesNode warning: {str(e)}"]
        }

    return {"leyes_results": base_results}

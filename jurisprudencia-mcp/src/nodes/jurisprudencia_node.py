"""
Nodo Agente de Jurisprudencia: Utiliza Descomposición de Consultas Doctrinales
guiada por el Checklist Procesal por Materia y Tool Calling para buscar precedentes vinculantes en PostgreSQL.
"""

import json
from typing import Any, Dict, List

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from src.config import get_llm, get_structured_llm
from src.prompts import MATERIA_TAXONOMY_CHECKLIST
from src.state import LegalGraphState
from src.tools.jurisprudencia_tool import buscar_jurisprudencia_hibrida


class JurisprudenciaQueryPlan(BaseModel):
    """Plan de sub-consultas técnicas para la base de jurisprudencia del TSJ y TCP."""
    sub_queries: List[str] = Field(
        description=(
            "Lista de 2 a 3 consultas doctrinales y procesales técnicas para buscar precedentes en el TSJ y TCP. "
            "Debe incluir: 1) El fondo sustantivo/causal, 2) La vía administrativa previa o requisitos de procedibilidad "
            "(ej. 'Jefatura Departamental de Trabajo conminatoria despido indirecto'), y 3) Plazos o carga probatoria."
        )
    )

JURISPRUDENCIA_EXPANSION_PROMPT = f"""Eres el especialista en doctrina y precedentes judiciales de Bolivia (TSJ y TCP) de AFIRUIS.
Tu tarea es descomponer la consulta del usuario en 2 a 3 términos de búsqueda jurídica precisos y técnicos, aplicando la siguiente matriz de interrogación profesional:

{MATERIA_TAXONOMY_CHECKLIST}

REGLAS DE GENERACIÓN DE SUB-CONSULTAS:
1. Eje Sustantivo: Extrae la figura jurídica central o derecho fundamental tutelado (ej. "despido indirecto falta de pago salarios AS TSJ", "usucapion decenal extraordinaria posesion").
2. Eje Procesal / Vía Previa: Si la materia es Laboral, incluye siempre la intervención de la "Jefatura Departamental de Trabajo", "conminatoria" o "vía administrativa". Si es Civil, incluye "oponibilidad", "conjunción accesión posesiones art 92", etc.
3. Emplea terminología técnica jurídica boliviana en lugar de frases coloquiales.
"""

class PrecedenteSeleccionado(BaseModel):
    nro_resolucion: str = Field(description="Número oficial de la resolución (ej. AS/0349/2010, SCP 0012/2019).")
    tribunal_sala: str = Field(description="Tribunal y sala de origen.")
    pertinencia: str = Field(description="DIRECTO_SUSTANTIVO, CONEXO_PROCESAL o IMPERTINENTE.")
    justificacion_seleccion: str = Field(description="Por qué este precedente resuelve el caso o delimita la regla jurídica.")

class ArbitroJurisprudencialReport(BaseModel):
    precedentes_seleccionados: List[PrecedenteSeleccionado] = Field(
        description="Top 2 o máximo 3 precedentes más limpios, pertinentes y vinculantes.",
        max_length=3
    )

PROMPT_ARBITRO_JURISPRUDENCIA = """Eres el Árbitro de Jurisprudencia Senior de AFIRUIS (Derecho Boliviano).
Tu misión es auditar los candidatos jurisprudenciales recuperados de la base de datos y SELECCIONAR ÚNICAMENTE los 2 o 3 precedentes más limpios, pertinentes y vinculantes para el caso concreto.

CRITERIOS DE SELECCIÓN Y PODA:
1. PODA DE IMPERTINENCIAS: Si un fallo trata sobre otra institución jurídica (ej. bonos de incentivo, SENASIR/renta de vejez, usucapión, beneficios de quinquenio) aunque comparta palabras con la consulta, DESCÁRTALO INMEDIATAMENTE.
2. PERTINENCIA DIRECTA: Prioriza fallos donde la ratio decidendi resuelva exactamente el supuesto fáctico planteado por el usuario.
3. JERARQUÍA Y CALIDAD: Si hay Sentencias Constitucionales Plurinacionales (TCP) sobre la tutela de derechos fundamentales, priorízalas junto a los Autos Supremos más emblemáticos del TSJ.
4. MÁXIMO 3 PRECEDENTES: Elige únicamente los 2 o 3 mejores. No agregues fallos redundantes ni ruido."""

def jurisprudencia_node(state: LegalGraphState) -> Dict[str, Any]:
    """
    Ejecuta el agente de jurisprudencia en dos etapas:
    Etapa 1: Recuperación híbrida amplia (BM25 + Vectorial RRF con boost a fichas doctrinales).
    Etapa 2: Árbitro de Jurisprudencia (LLM Judge) que poda impertinencias y selecciona el Top-3 Supremo.
    """
    active_query = state.get("contextualized_query") or state.get("query", "")
    materia = state.get("materia_filter", None)
    llm = get_llm(temperature=0.0, node_name="jurisprudencia_node")

    # 1. Detección heurística de tipos de jurisprudencia solicitados (TSJ y TCP)
    q_lower = active_query.lower()
    tipos_detectados = []
    for tipo_kw in [
        "fundadora", "reiteradora", "moduladora", "integradora", "conceptual",
        "confirmadora", "indicativa", "reconductora", "sistematizadora", "mutadora", "aplicadora"
    ]:
        if tipo_kw in q_lower:
            tipos_detectados.append(tipo_kw.capitalize())

    base_results = []
    seen_ids = set()

    if len(tipos_detectados) >= 2:
        for tipo in tipos_detectados:
            sub_res = buscar_jurisprudencia_hibrida.invoke({
                "query": active_query,
                "materia": materia,
                "tipo_jurisprudencia": tipo,
                "limit": 4
            })
            for r in sub_res:
                rid = r.get("chunk_id") or r.get("nro_resolucion")
                if rid not in seen_ids:
                    seen_ids.add(rid)
                    base_results.append(r)
    elif len(tipos_detectados) == 1:
        sub_res = buscar_jurisprudencia_hibrida.invoke({
            "query": active_query,
            "materia": materia,
            "tipo_jurisprudencia": tipos_detectados[0],
            "limit": 6
        })
        base_results = sub_res
    else:
        # Descomposición de consultas con Checklist Procesal
        sub_queries = [active_query]
        try:
            expansion_llm = get_structured_llm(llm, JurisprudenciaQueryPlan)
            plan = expansion_llm.invoke([
                SystemMessage(content=JURISPRUDENCIA_EXPANSION_PROMPT),
                HumanMessage(content=f"Consulta jurídica del usuario: {active_query}\nMateria identificada: {materia or 'General'}")
            ])
            if plan and plan.sub_queries:
                sub_queries = plan.sub_queries
        except Exception:
            sub_queries = [active_query]

        for sq in sub_queries:
            sub_res = buscar_jurisprudencia_hibrida.invoke({
                "query": sq,
                "materia": materia,
                "limit": 4
            })
            for r in sub_res:
                rid = r.get("chunk_id") or r.get("nro_resolucion")
                if rid not in seen_ids:
                    seen_ids.add(rid)
                    base_results.append(r)

    for r in base_results:
        rid = r.get("chunk_id") or r.get("nro_resolucion")
        seen_ids.add(rid)

    # 2. Árbitro de Jurisprudencia (Two-Stage Selection / Hierarchical Reranking)
    arbitro_errors = []
    if len(base_results) > 3:
        try:
            vistos_arbitro = {}
            for r in base_results:
                nro = str(r.get("nro_resolucion") or r.get("resolucion_id") or "")
                if nro and nro not in vistos_arbitro:
                    vistos_arbitro[nro] = {
                        "nro_resolucion": nro,
                        "sala": r.get("sala"),
                        "restrictor": r.get("restrictor"),
                        "maxima": r.get("maxima"),
                        "texto_snippet": r.get("texto", "")[:450]
                    }

            candidatos_para_evaluar = list(vistos_arbitro.values())
            arbitro_llm = get_structured_llm(llm, ArbitroJurisprudencialReport)

            report: ArbitroJurisprudencialReport = arbitro_llm.invoke([
                SystemMessage(content=PROMPT_ARBITRO_JURISPRUDENCIA),
                HumanMessage(content=(
                    f"Consulta del caso: {active_query}\nMateria: {materia or 'General'}\n\n"
                    f"Candidatos recuperados de la base de datos:\n"
                    f"{json.dumps(candidatos_para_evaluar, ensure_ascii=False, indent=2)}"
                ))
            ])

            if report and report.precedentes_seleccionados:
                nros_elegidos = {p.nro_resolucion.strip().lower() for p in report.precedentes_seleccionados}
                resultados_filtrados = []
                seen_final = set()
                for r in base_results:
                    r_nro = str(r.get("nro_resolucion") or "").strip().lower()
                    if any(elegido in r_nro or r_nro in elegido for elegido in nros_elegidos):
                        if r_nro not in seen_final:
                            seen_final.add(r_nro)
                            resultados_filtrados.append(r)

                if resultados_filtrados:
                    base_results = resultados_filtrados
                else:
                    base_results = base_results[:3]
            else:
                base_results = base_results[:3]
        except Exception as e_arb:
            arbitro_errors.append(f"ArbitroJurisprudencia warning: {str(e_arb)}")
            base_results = base_results[:3]
    else:
        base_results = base_results[:3]

    response_dict = {"jurisprudencia_results": base_results}
    if arbitro_errors:
        response_dict["errors"] = arbitro_errors
    return response_dict

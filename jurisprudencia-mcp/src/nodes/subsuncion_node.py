"""
Nodo de Subsunción y Encaje Fáctico: Clasifica rigurosamente cada norma y precedente judicial recuperado,
descarta elementos impertinentes y formula los matices obligatorios para evitar overclaims.
"""

import json
from typing import Any, Dict, List, Literal, Optional

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from src.config import get_llm, get_structured_llm
from src.prompts import AFIRUIS_SUBSUNCION_PROMPT
from src.state import LegalGraphState


class EvaluacionSubsuncion(BaseModel):
    id_fuente: str = Field(
        description="Identificador de la norma o resolución (ej. 'DS 28699 Art. 9', 'AS/0246/2020', 'Código Civil Art. 138')."
    )
    alcance_real: str = Field(
        description="Resumen conciso de lo que realmente regula o resuelve la norma o fallo."
    )
    tipo_encaje: Literal["DIRECTO", "CONEXO_POSTERIOR", "NO_APLICA"] = Field(
        description=(
            "DIRECTO si resuelve o tipifica la causal principal del caso; "
            "CONEXO_POSTERIOR si regula un efecto, trámite previo o liquidación posterior; "
            "NO_APLICA si es impertinente."
        )
    )
    matiz_obligatorio: Optional[str] = Field(
        default=None,
        description=(
            "Matiz técnico obligatorio que DEBE explicitarse si el encaje es CONEXO_POSTERIOR para no inducir a error "
            "(ej. 'Regula el plazo para pagar el finiquito tras el despido, NO el plazo para que el impago configure despido indirecto')."
        )
    )

class SubsuncionReport(BaseModel):
    evaluaciones: List[EvaluacionSubsuncion] = Field(
        description="Lista de evaluaciones de subsunción para cada una de las fuentes recuperadas."
    )

def subsuncion_node(state: LegalGraphState) -> Dict[str, Any]:
    """
    Evalúa la pertinencia fáctica de todas las fuentes recuperadas y genera los matices obligatorios.
    """
    query = state.get("contextualized_query") or state.get("query", "")
    leyes = state.get("leyes_results", [])
    juris = state.get("jurisprudencia_results", [])
    analisis = state.get("analisis_estructurado", [])

    # Si no hay fuentes recuperadas, pasa directamente
    if not leyes and not juris and not analisis:
        return {"subsuncion_analisis": []}

    fuentes_resumen = []

    # Agregar leyes
    for lr in leyes:
        fuentes_resumen.append({
            "tipo": "NORMA_LEY",
            "id_fuente": lr.get("titulo", "") or lr.get("norma", ""),
            "extracto": lr.get("extracto", "")[:350]
        })

    # Agregar jurisprudencia estructurada o cruda
    if analisis:
        for a in analisis:
            nro = getattr(a, "nro_resolucion_fuente", None) or (a.get("nro_resolucion_fuente") if isinstance(a, dict) else "Auto Supremo")
            ratio_obj = getattr(a, "ratio_decidendi", None) or (a.get("ratio_decidendi") if isinstance(a, dict) else None)
            if hasattr(ratio_obj, "argumento"):
                ratio_txt = ratio_obj.argumento
            elif isinstance(ratio_obj, dict):
                ratio_txt = ratio_obj.get("argumento", "")
            else:
                ratio_txt = str(ratio_obj or "")

            restrictor = getattr(a, "restrictor", None) or (a.get("restrictor") if isinstance(a, dict) else "")
            tesis = getattr(a, "tesis_juridica_central", None) or (a.get("tesis_juridica_central") if isinstance(a, dict) else "")

            cf = getattr(a, "conciliacion_factica", None) or (a.get("conciliacion_factica") if isinstance(a, dict) else None)
            cf_txt = ""
            if cf:
                if hasattr(cf, "matiz_reconciliacion") and cf.matiz_reconciliacion:
                    cf_txt = f" | Conciliacion: {cf.matiz_reconciliacion}"
                elif isinstance(cf, dict) and cf.get("matiz_reconciliacion"):
                    cf_txt = f" | Conciliacion: {cf.get('matiz_reconciliacion')}"

            resumen_fallo = f"Restrictor: {restrictor} | Tesis: {tesis} | Ratio: {ratio_txt}{cf_txt}"
            fuentes_resumen.append({
                "tipo": "JURISPRUDENCIA",
                "id_fuente": str(nro),
                "extracto": resumen_fallo[:500]
            })
    elif juris:
        for j in juris:
            fuentes_resumen.append({
                "tipo": "JURISPRUDENCIA",
                "id_fuente": j.get("nro_resolucion", "Auto Supremo"),
                "extracto": f"Restrictor: {j.get('restrictor', '')} | Texto: {j.get('texto', '')}"[:450]
            })

    llm = get_llm(temperature=0.0, node_name="subsuncion_node")
    structured_llm = get_structured_llm(llm, SubsuncionReport)

    mensajes = [
        SystemMessage(content=AFIRUIS_SUBSUNCION_PROMPT),
        HumanMessage(content=(
            f"Consulta fáctica del caso: {query}\n\n"
            f"Fuentes jurídicas a evaluar:\n{json.dumps(fuentes_resumen, ensure_ascii=False, indent=2)}"
        ))
    ]

    try:
        report: SubsuncionReport = structured_llm.invoke(mensajes)
        evaluaciones = report.evaluaciones if report else []

        # Mapear IDs clasificados
        ids_conexos = {e.id_fuente.strip().lower() for e in evaluaciones if e.tipo_encaje == "CONEXO_POSTERIOR"}
        ids_no_aplica = {e.id_fuente.strip().lower() for e in evaluaciones if e.tipo_encaje == "NO_APLICA"}

        fuentes_sustantivas = []
        fuentes_consecuencia = []

        # 1. Poda y partición física de Leyes
        leyes_filtradas = []
        for lr in leyes:
            titulo = (lr.get("titulo", "") or lr.get("norma", "")).lower()
            if any(descarte in titulo for descarte in ids_no_aplica):
                continue  # PURGA TOTAL

            lr_copy = dict(lr)
            if any(conexo in titulo for conexo in ids_conexos):
                matiz = next((e.matiz_obligatorio for e in evaluaciones if e.id_fuente.strip().lower() in titulo and e.matiz_obligatorio), None)
                if matiz:
                    lr_copy["matiz_obligatorio"] = matiz
                fuentes_consecuencia.append(lr_copy)
            else:
                fuentes_sustantivas.append(lr_copy)
            leyes_filtradas.append(lr_copy)

        # 2. Poda y partición física de Jurisprudencia
        analisis_filtrado = []
        if analisis:
            for a in analisis:
                nro_str = str(getattr(a, "nro_resolucion_fuente", None) or (a.get("nro_resolucion_fuente") if isinstance(a, dict) else "")).lower()
                if any(descarte in nro_str or nro_str in descarte for descarte in ids_no_aplica):
                    continue  # PURGA TOTAL

                a_dump = a.model_dump() if hasattr(a, "model_dump") else dict(a)
                if any(conexo in nro_str or nro_str in conexo for conexo in ids_conexos):
                    matiz = next((e.matiz_obligatorio for e in evaluaciones if (e.id_fuente.strip().lower() in nro_str or nro_str in e.id_fuente.strip().lower()) and e.matiz_obligatorio), None)
                    if matiz:
                        a_dump["matiz_obligatorio"] = matiz
                    fuentes_consecuencia.append(a_dump)
                else:
                    fuentes_sustantivas.append(a_dump)
                analisis_filtrado.append(a)

        juris_filtrado = []
        if juris:
            for j in juris:
                nro_str = str(j.get("nro_resolucion", "")).lower()
                if not any(descarte in nro_str or nro_str in descarte for descarte in ids_no_aplica):
                    juris_filtrado.append(j)

        return {
            "subsuncion_analisis": [e.model_dump() for e in evaluaciones],
            "fuentes_sustantivas_directas": fuentes_sustantivas,
            "fuentes_consecuencia_procesal": fuentes_consecuencia,
            "leyes_results": leyes_filtradas,
            "analisis_estructurado": analisis_filtrado,
            "jurisprudencia_results": juris_filtrado
        }
    except Exception as e:
        return {
            "subsuncion_analisis": [],
            "errors": [f"SubsuncionNode warning: {str(e)}"]
        }

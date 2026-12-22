"""
Nodo de Síntesis: Genera el dictamen jurídico estructurado integrando
la jurisprudencia, la legislación, la subsunción con matices obligatorios y el hilo conversacional previo.
"""

import json
from typing import Any, Dict

from langchain_core.messages import HumanMessage, SystemMessage

from src.config import get_llm
from src.prompts import AFIRUIS_SINTESIS_PROMPT
from src.state import LegalGraphState


def sintesis_node(state: LegalGraphState) -> Dict[str, Any]:
    """
    Sintetiza la información recuperada en un dictamen legal formal de AFIRUIS,
    respetando los matices de subsunción obligatorios.
    """
    query = state.get("query", "")
    context_query = state.get("contextualized_query", query)
    analisis_data = state.get("analisis_estructurado", [])
    juris_raw = state.get("jurisprudencia_results", [])
    leyes_data = state.get("leyes_results", [])
    subsuncion_data = state.get("subsuncion_analisis", [])
    messages = state.get("messages", [])

    # Extraer breve contexto de los turnos previos (máximo 3 turnos anteriores)
    history_summary = []
    for msg in messages[-4:-1]:
        role = "Abogado" if msg.type == "human" else "AFIRUIS"
        history_summary.append(f"{role}: {msg.content[:200]}...")

    history_text = "\n".join(history_summary) if history_summary else "Inicio de la conversación."

    # Formatear jurisprudencia estructurada (o cruda en fallback)
    if analisis_data:
        dumped_analisis = [
            a.model_dump() if hasattr(a, "model_dump") else a
            for a in analisis_data
        ]
        juris_text = json.dumps(dumped_analisis, indent=2, ensure_ascii=False)
    elif juris_raw:
        juris_text = json.dumps(juris_raw, indent=2, ensure_ascii=False)
    else:
        juris_text = "No se requirió o no se encontró jurisprudencia específica."

    # Formatear instrucciones de subsunción y matices obligatorios
    subsuncion_text = ""
    if subsuncion_data:
        subsuncion_lines = []
        for s in subsuncion_data:
            encaje = s.get("tipo_encaje", "DIRECTO")
            id_f = s.get("id_fuente", "")
            matiz = s.get("matiz_obligatorio")
            if encaje == "CONEXO_POSTERIOR" and matiz:
                subsuncion_lines.append(f"• [ENCAJE CONEXO / POSTERIOR] {id_f}: MATIZ OBLIGATORIO -> {matiz}")
            elif encaje == "DIRECTO":
                subsuncion_lines.append(f"• [ENCAJE DIRECTO] {id_f}: Aplica a la causal principal sustantiva.")
        if subsuncion_lines:
            subsuncion_text = "\n=== REGLAS DE SUBSUNCIÓN Y MATICES OBLIGATORIOS (OBLIGATORIO RESPETAR) ===\n" + "\n".join(subsuncion_lines) + "\n"

    fuentes_directas = state.get("fuentes_sustantivas_directas")
    fuentes_consecuencia = state.get("fuentes_consecuencia_procesal")

    # Normalizar enlaces para desambiguar por sala y evitar adopción de URLs de Lexivox
    for f in (fuentes_directas or []):
        nro = f.get("tipo_numero_resolucion") or f.get("nro_resolucion") or f.get("nro_resolucion_fuente")
        sala_val = str(f.get("sala", "")).lower()
        sala_param = "Social" if "social" in sala_val else ("Civil" if "civil" in sala_val else ("Penal" if "penal" in sala_val else ""))
        if nro and "AS/" in str(nro):
            clean_nro = str(nro).split()[0].replace("AS/", "AS/")
            sala_qs = f"&sala={sala_param}" if sala_param else ""
            f["link_oficial"] = f"/api/v1/jurisprudencia/render?id={clean_nro}{sala_qs}"
    for f in (fuentes_consecuencia or []):
        nro = f.get("tipo_numero_resolucion") or f.get("nro_resolucion") or f.get("nro_resolucion_fuente")
        sala_val = str(f.get("sala", "")).lower()
        sala_param = "Social" if "social" in sala_val else ("Civil" if "civil" in sala_val else ("Penal" if "penal" in sala_val else ""))
        if nro and "AS/" in str(nro):
            clean_nro = str(nro).split()[0].replace("AS/", "AS/")
            sala_qs = f"&sala={sala_param}" if sala_param else ""
            f["link_oficial"] = f"/api/v1/jurisprudencia/render?id={clean_nro}{sala_qs}"

    # Inyección de checklist procesal dinámico según la materia
    materia = state.get("materia_filter") or ""
    q_all = (query + " " + context_query).lower()
    checklist_materia = ""
    if materia.lower() in ("social", "laboral") or any(w in q_all for w in ("despido", "sueldo", "salario", "trabajador", "finiquito", "desahucio")):
        checklist_materia = """
⚡ CHECKLIST DOGMÁTICO OBLIGATORIO DE DERECHO LABORAL BOLIVIANO:
1. DESPIDO INDIRECTO Y FUNDAMENTO LEGAL SUSTANTIVO VIGENTE:
   - Base positiva en la LGT: Arts. 52 y 53 de la LGT (periodicidad legal obligatoria mensual para empleados) y Art. 13 de la LGT (indemnización y desahucio por retiro forzoso involuntario). Advierte con precisión técnica que el preaviso del Art. 12 fue declarado inconstitucional y expulsado por la SCP 0009/2017 de 24 de marzo.
   - Evolución del D.S. de 9 de marzo de 1937 Art. 2: Aclara que, aunque dicho artículo fue formalmente derogado por la Disposición Única del D.S. Nº 3770 de 2019, la Sala Social del TSJ (Auto Supremo Nº 0792/2021) ratificó la plena vigencia de la figura del despido indirecto anclándola en los Arts. 52, 53 y 13 de la LGT.
   - Rango constitucional: Arts. 46.I núm. 1 y 48 de la CPE (intangibilidad, irrenunciabilidad y carácter alimentario del salario frente a moras patronales).
2. ANTICIPACIÓN DE EXCEPCIONES PATRONALES (ABANDONO DE TRABAJO):
   - Advierte el grave riesgo procesal: ante el retiro del dependiente por falta de pago, la parte empleadora previsiblemente opondrá la excepción de abandono de trabajo por más de 6 días continuos (Art. 16 inc. e LGT y Art. 9 inc. g DR-LGT).
   - Medida procesal preventiva: Para neutralizar dicha excepción y blindar el desahucio, el trabajador debe formalizar la comunicación escrita de su retiro por despido indirecto o presentar denuncia formal inmediata ante la Jefatura de Trabajo antes de que transcurran los 6 días.
3. VÍA ADMINISTRATIVA PREVIA Y SUS LÍMITES:
   - La denuncia ante la Jefatura Departamental de Trabajo opera en sede de conciliación previa potestativa (R.M. 868/10 y Art. 105 CPT). No tiene jurisdicción coactiva para ordenar pagos ni dictar sentencias; si no hay acuerdo conciliatorio, la vía forzosa es la Demanda Laboral ante el Juzgado del Trabajo y Seguridad Social.
4. INVERSIÓN CATEGÓRICA DE LA CARGA DE LA PRUEBA (ART. 66 CPT):
   - Cita expresamente los Arts. 3 inc. h), 66 y 150 del Código Procesal del Trabajo (CPT): el Art. 66 CPT impone de manera especial y categórica al empleador la carga probatoria exclusiva de demostrar el pago efectivo de salarios y beneficios reclamados mediante planillas visadas por el Ministerio de Trabajo, boletas firmadas o extractos bancarios.
5. CONSECUENCIAS Y LIQUIDACIÓN POSTERIOR (D.S. 28699 ART. 9):
   - El empleador debe cancelar el finiquito en el plazo fatal de 15 días calendario tras la desvinculación; a su vencimiento, la ley impone de forma imperativa la actualización del monto adeudado en UFVs más una multa sancionatoria del 30% sobre el saldo insoluto.
"""

    if fuentes_directas is not None or fuentes_consecuencia is not None:
        bloque_directo = json.dumps(fuentes_directas or [], indent=2, ensure_ascii=False)
        bloque_consecuencia = json.dumps(fuentes_consecuencia or [], indent=2, ensure_ascii=False)

        cuerpo_fuentes = f"""
=== 1. FUENTES SUSTANTIVAS DE ENCAJE DIRECTO (ÚNICAS PARA RESOLVER EL FONDO Y TIPIFICAR LA CAUSAL) ===
{bloque_directo if fuentes_directas else 'No se identificaron fuentes directas específicas.'}

=== 2. FUENTES DE PROCEDIMIENTO Y LIQUIDACIÓN POSTERIOR (EXCLUSIVAS PARA LA SECCIÓN DE TRÁMITE O LIQUIDACIÓN) ===
{bloque_consecuencia if fuentes_consecuencia else 'No se identificaron normas accesorias o de liquidación posterior.'}

⚠️ ADVERTENCIA ESTRICTA DE COMPARTIMENTACIÓN Y ENLACES:
- Las fuentes del Bloque 1 son las ÚNICAS que determinan si el hecho fáctico configura la causal sustantiva y genera el derecho reclamado.
- Las fuentes del Bloque 2 (ej. plazos de cancelación de finiquito y multas por mora patronal) NUNCA deben citarse como causal sustantiva del hecho generador; su cita queda estrictamente reservada para explicar la liquidación y consecuencias sobrevenidas tras consolidada la desvinculación.
- Los enlaces de resoluciones judiciales TSJ deben ser SIEMPRE `/api/v1/jurisprudencia/render?id=AS/...`. JAMÁS coloques enlaces de Lexivox a los Autos Supremos.
"""
    else:
        cuerpo_fuentes = f"""
=== ANÁLISIS DOGMÁTICO Y PRECEDENTES (TSJ / TCP BOLIVIA) ===
{juris_text}

=== LEGISLACIÓN Y NORMAS RECUPERADAS (BASE LOCAL / LEXIVOX) ===
{json.dumps(leyes_data, indent=2, ensure_ascii=False) if leyes_data else 'No se requirieron o no se encontraron normas específicas.'}
"""

    context_text = f"""
=== CONTEXTO DEL DIÁLOGO PREVIO ===
{history_text}

=== CONSULTA ACTUAL DEL ABOGADO ===
Pregunta formulada: {query}
Consulta contextualizada: {context_query}
{subsuncion_text}
{checklist_materia}
{cuerpo_fuentes}
"""

    llm = get_llm(temperature=0.0, node_name="sintesis_node")
    llm_messages = [
        SystemMessage(content=AFIRUIS_SINTESIS_PROMPT),
        HumanMessage(content=context_text)
    ]

    try:
        response = llm.invoke(llm_messages)
        sintesis_text = response.text
    except Exception as e:
        sintesis_text = f"Error al generar la síntesis jurídica: {str(e)}"

    return {"sintesis": sintesis_text}

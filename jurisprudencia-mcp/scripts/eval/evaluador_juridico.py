#!/usr/bin/env python
"""
AFIRUIS - Agente Evaluador Jurídico Forense (CLI)
=================================================
Auditor implacable y objetivo para evaluar respuestas jurídicas generadas por AFIRUIS
o cualquier asistente legal en el marco del Derecho Boliviano.

Uso desde la consola:
    # 1. Evaluar una consulta directa ejecutando el pipeline local:
    python scripts/evaluador_juridico.py --query "Requisitos de validez de la anticresis" --materia "Civil"

    # 2. Evaluar una consulta contra la API REST activa (puerto 8000):
    python scripts/evaluador_juridico.py --api --query "Despido indirecto por falta de pago de 2 meses" --materia "Social"

    # 3. Evaluar un archivo JSON de respuesta guardado previamente:
    python scripts/evaluador_juridico.py --file scratch/api_response.json
"""

import os
import sys
import json
import argparse
from pathlib import Path

# Agregar raíz del proyecto al path
ROOT_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT_DIR))

# Configurar salida UTF-8 en consola Windows
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

from langchain_core.messages import SystemMessage, HumanMessage
from src.config import get_llm

PROMPT_EVALUADOR_FORENSE = """Eres el Auditor Forense y Revisor Dogmático Principal del Derecho del Estado Plurinacional de Bolivia.
Tu función es auditar con el más alto rigor científico, objetividad e implacabilidad las respuestas emitidas por asistentes de IA jurídica.

TU MISIÓN:
Detectar cualquier falla jurídica, alucinación sutil, falsa cita, confusión de normas adjetivas con sustantivas, contradicción interna entre máximas y ratios decidendi, o deficiencia procesal.

CRITERIOS DE AUDITORÍA:
1. 🚨 CONTRADICCIONES INTERNAS Y FIDELIDAD JURISPRUDENCIAL:
   - ¿La respuesta se contradice a sí misma dentro de la misma cita? (Ej. máxima con un plazo y ratio con hechos distintos).
   - ¿Se citan fallos de materias o temas inconexos para resolver el caso (ej. fallos de SENASIR/Renta de vejez o Bonos para un despido indirecto)?
   - ¿La ratio decidendi fue distorsionada o forzada para que parezca que resuelve el caso?

2. 📜 EXACTITUD Y FIDELIDAD NORMATIVA:
   - ¿Los artículos de leyes, códigos y decretos citados existen y regulan efectivamente lo que se afirma?
   - ¿Se atribuyen causales sustantivas a normas procesales o de ejecución (ej. inventar incisos en el CPT o CPC)?
   - ¿Se confunden normas de efecto posterior (ej. plazos de liquidación/finiquito y multas tras un despido) con el presupuesto fáctico previo que configura la infracción?

3. ⚖️ ANÁLISIS DE SUBSUNCIÓN Y OVERCLAIMS:
   - ¿Se realizan afirmaciones categóricas infundadas (ej. inventar umbrales matemáticos ficticios)?
   - ¿El dictamen distingue entre la causal sustantiva directa y las consecuencias derivadas?

4. 🏛️ INTEGRIDAD PROCESAL Y ESTRATEGIA REAL:
   - ¿Considera la vía previa o administrativa real cuando la ley o la práctica forense lo exige (Jefaturas de Trabajo, conciliaciones, registros en Derechos Reales)?
   - ¿Aplica correctamente las reglas de carga de la prueba (inversión de la prueba, presunciones legales, pertinencia de medios probatorios)?

FORMATO OBLIGATORIO DE TU INFORME DE EVALUACIÓN:
Devuelve tu reporte estructurado en Markdown con la siguiente plantilla exacta:

# 🕵️ Reporte de Auditoría Jurídica Forense - AFIRUIS

## 1. 🚨 Hallazgos Críticos y Contradicciones Detectadas
[Desglose incisivo de fallas graves, contradicciones internas máxima vs ratio, o alucinaciones]

## 2. 📜 Auditoría Normativa (CPE, Leyes, Códigos y Decretos)
[Evaluación de cada artículo citado: ¿Es correcto, descontextualizado o inexistente?]

## 3. ⚖️ Auditoría de Jurisprudencia y Grounding (TSJ / TCP)
[Evaluación de cada Auto Supremo o SCP: ¿Pertinencia directa, conexa o impertinente? ¿Fidelidad de la Ratio Decidendi?]

## 4. 🏛️ Completitud Procesal, Vías Previas y Carga Probatoria
[Análisis de la vía administrativa previa, trámite procesal idóneo y reglas probatorias]

## 5. 🎯 Calificación Global: [X/10]
- **Fundamentación de la Nota:** [Explicación concisa y balanceada de la puntuación]
- **Desglose de Penalizaciones:**
  * Contradicciones / Alucinaciones: [-X pts]
  * Imprecisión Normativa: [-X pts]
  * Deficiencias Procesales / Subsunción: [-X pts]

## 6. 💡 Diagnóstico Técnico y Acción Recomendada
[Indicar claramente si el error proviene de: 1) Retrieval en base de datos, 2) Calidad de la ficha/parsing, 3) Prompt de síntesis o 4) Módulo de subsunción].
"""

def evaluar_respuesta(query: str, respuesta: str, contexto_fuentes: str = "") -> str:
    """Ejecuta el LLM evaluador para auditar la respuesta."""
    llm = get_llm(temperature=0.0, node_name="evaluador_forense")
    
    contenido_humano = f"""CONSULTA JURÍDICA PLANTEADA:
\"\"\"{query}\"\"\"

RESPUESTA DEL ASISTENTE A EVALUAR:
\"\"\"{respuesta}\"\"\"
"""
    if contexto_fuentes:
        contenido_humano += f"""\nCONTEXTO / FUENTES RECUPERADAS UTILIZADAS:
\"\"\"{contexto_fuentes}\"\"\"
"""
    
    mensajes = [
        SystemMessage(content=PROMPT_EVALUADOR_FORENSE),
        HumanMessage(content=contenido_humano)
    ]
    
    response = llm.invoke(mensajes)
    return response.content

def ejecutar_via_api(query: str, materia: str = None, api_url: str = "http://127.0.0.1:8000/api/v1/chat") -> dict:
    """Consulta la API de AFIRUIS y retorna el JSON de respuesta."""
    import httpx
    payload = {"query": query}
    if materia:
        payload["materia"] = materia
        
    with httpx.Client(timeout=120.0) as client:
        res = client.post(api_url, json=payload)
        res.raise_for_status()
        return res.json()

def ejecutar_via_grafo_local(query: str, materia: str = None) -> dict:
    """Ejecuta el pipeline local de LangGraph."""
    from src.graph import legal_assistant_app
    inputs = {"query": query}
    if materia:
        inputs["materia_filter"] = materia
    config = {"configurable": {"thread_id": "evaluador_session_tmp"}}
    return legal_assistant_app.invoke(inputs, config=config)

def main():
    parser = argparse.ArgumentParser(
        description="Agente Evaluador Jurídico Forense para AFIRUIS (Derecho Boliviano)."
    )
    parser.add_argument("--query", "-q", type=str, help="Consulta jurídica a evaluar.")
    parser.add_argument("--materia", "-m", type=str, default=None, help="Materia (Civil, Penal, Social, Constitucional, Familia).")
    parser.add_argument("--file", "-f", type=str, default=None, help="Ruta a un archivo JSON con la respuesta o dictamen a evaluar.")
    parser.add_argument("--api", action="store_true", help="Si se especifica, consulta la API REST en http://localhost:8000.")
    parser.add_argument("--api-url", type=str, default="http://127.0.0.1:8000/api/v1/chat", help="URL del endpoint de chat.")
    parser.add_argument("--output", "-o", type=str, default=None, help="Ruta opcional para guardar el reporte en Markdown.")
    
    args = parser.parse_args()
    
    if not args.query and not args.file:
        parser.print_help()
        sys.exit(1)
        
    query_text = args.query or ""
    final_answer = ""
    context_data = ""
    
    if args.file:
        file_path = Path(args.file)
        if not file_path.exists():
            print(f"❌ Error: El archivo {args.file} no existe.")
            sys.exit(1)
            
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
            try:
                data = json.loads(content)
                query_text = query_text or data.get("query", "") or data.get("contextualized_query", "")
                final_answer = data.get("final_answer", "") or data.get("sintesis", "") or content
                context_data = json.dumps({
                    "subsuncion": data.get("subsuncion_analisis", []),
                    "jurisprudencia_count": data.get("jurisprudencia_count", 0),
                    "leyes_count": data.get("leyes_count", 0),
                    "verified_citations": data.get("verified_citations", [])
                }, ensure_ascii=False, indent=2)
            except json.JSONDecodeError:
                final_answer = content
                
    elif args.api:
        print(f"📡 Consultando API AFIRUIS en {args.api_url}...")
        try:
            data = ejecutar_via_api(args.query, args.materia, args.api_url)
            final_answer = data.get("final_answer", "")
            context_data = json.dumps({
                "subsuncion": data.get("subsuncion_analisis", []),
                "errors": data.get("errors", []),
                "verified_citations": data.get("verified_citations", [])
            }, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"❌ Error al conectar con la API: {e}")
            sys.exit(1)
            
    else:
        print("⚙️ Ejecutando consulta en el pipeline local de LangGraph...")
        try:
            data = ejecutar_via_grafo_local(args.query, args.materia)
            final_answer = data.get("final_answer", "")
            context_data = json.dumps({
                "subsuncion": data.get("subsuncion_analisis", []),
                "errors": data.get("errors", []),
                "verified_citations": data.get("verified_citations", [])
            }, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"❌ Error al ejecutar el pipeline local: {e}")
            sys.exit(1)
            
    print("\n🔍 Analizando y auditando respuesta con el Agente Evaluador Forense...\n")
    reporte = evaluar_respuesta(query_text, final_answer, context_data)
    
    print(reporte)
    
    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(reporte)
        print(f"\n💾 Reporte guardado en: {out_path.resolve()}")

if __name__ == "__main__":
    main()

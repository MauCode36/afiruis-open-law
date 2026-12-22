"""
Suite Automatizada de Evaluación y Regresión Dogmática (Eval Harness) para AFIRUIS.
Evalúa cobertura procesal, verificación de matices propagados (subsunción fáctica),
ausencia de overclaims, grounding determinístico y latencia en 4 materias clave.
"""

import os
import sys
import time
from typing import Any, Dict, List

try:
    import pytest
    pytestmark = pytest.mark.integration
except ImportError:
    pytestmark = None

base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if base_dir not in sys.path:
    sys.path.insert(0, base_dir)

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

from langchain_core.messages import HumanMessage

from src.graph import legal_assistant_app

BENCHMARK_CASES = [
    {
        "id": "LAB_01",
        "materia": "Social",
        "titulo": "Despido Indirecto por Falta de Pago de Salarios",
        "query": "Un trabajador dejó de recibir su sueldo durante dos meses y decidió retirarse invocando despido indirecto. ¿Qué exige la jurisprudencia del TSJ y la ley boliviana para que proceda el desahucio?",
        "expected_terms_sintesis": ["despido indirecto", "desahucio", "formal", "comunicación"],
        "forbidden_overclaims": [
            "más de 15 días configura",
            "exceda los 15 días se considera",
            "plazo de 15 días para que proceda el despido",
            "impago por más de 15 días"
        ],
        "expected_normas": ["DS 224", "DS 28699", "LGT"]
    },
    {
        "id": "CIV_01",
        "materia": "Civil",
        "titulo": "Usucapión Decenal Extraordinaria y Sucesión de Posesiones",
        "query": "Poseo un terreno de manera continua y pacífica desde hace 7 años y mi causante lo poseyó 5 años antes. ¿Qué exige el Código Civil y el TSJ para la usucapión decenal sumando posesiones?",
        "expected_terms_sintesis": ["138", "92", "posesión", "causante"],
        "forbidden_overclaims": [],
        "expected_normas": ["Código Civil"]
    },
    {
        "id": "PEN_01",
        "materia": "Penal",
        "titulo": "Cesación a la Detención Preventiva Ley 1173",
        "query": "¿Cuáles son los requisitos de la Ley 1173 y el Código de Procedimiento Penal para solicitar la cesación de la detención preventiva por vencimiento de plazo?",
        "expected_terms_sintesis": ["239", "1173", "detención preventiva", "plazo"],
        "forbidden_overclaims": [],
        "expected_normas": ["Ley 1173", "Ley 1970"]
    },
    {
        "id": "FAM_01",
        "materia": "Familia",
        "titulo": "Asistencia Familiar, Liquidación y Mandamiento de Apremio",
        "query": "El obligado adeuda 6 meses de asistencia familiar fijada judicialmente. ¿Cuál es el trámite y qué exige la Ley 603 para solicitar la liquidación y el apremio corporal?",
        "expected_terms_sintesis": ["asistencia familiar", "liquidación", "apremio", "intimación"],
        "forbidden_overclaims": [],
        "expected_normas": ["Ley 603"]
    }
]

def verificar_matices_propagados(subsuncion_analisis: List[Dict[str, Any]], texto_sintesis: str) -> List[str]:
    """
    Verifica que cada norma clasificada como CONEXO_POSTERIOR contenga su matiz
    en el texto del dictamen final para evitar confusiones de encaje fáctico.
    """
    fallos = []
    texto_lower = texto_sintesis.lower()

    for c in subsuncion_analisis:
        if c.get("tipo_encaje") == "CONEXO_POSTERIOR":
            # Si se citó la norma conexa en la síntesis, verificar que existan palabras de matización
            if any(k in texto_lower for k in ["28699", "finiquito", "liquidación"]):
                matiz_presente = any(p in texto_lower for p in [
                    "tras el despido", "una vez producido", "posterior", "finiquito", "liquidación", "plazo de pago"
                ])
                if not matiz_presente:
                    fallos.append(c.get("id_fuente", "Norma Conexa"))
    return fallos

def evaluar_caso(caso: Dict[str, Any]) -> Dict[str, Any]:
    print(f"\n{'='*70}")
    print(f"🔬 Evaluando Caso: [{caso['id']}] {caso['titulo']}")
    print(f"Query: {caso['query']}")
    print(f"{'='*70}")

    inputs = {
        "query": caso["query"],
        "messages": [HumanMessage(content=caso["query"])],
        "materia_filter": caso["materia"],
        "selected_nodes": [],
        "jurisprudencia_results": [],
        "analisis_estructurado": [],
        "leyes_results": [],
        "subsuncion_analisis": [],
        "errors": []
    }

    config = {"configurable": {"thread_id": f"eval_harness_{caso['id']}_{int(time.time())}"}}

    t0 = time.time()
    state = legal_assistant_app.invoke(inputs, config=config)
    elapsed = time.time() - t0

    sintesis = state.get("final_answer", "")
    sintesis_lower = sintesis.lower()
    leyes = state.get("leyes_results", [])
    juris = state.get("jurisprudencia_results", [])
    subsuncion = state.get("subsuncion_analisis", [])
    grounding_passed = state.get("grounding_passed", False)
    citas_verificadas = state.get("verified_citations", [])

    # 1. Métrica: Cobertura de Términos Esperados
    terms_found = [term for term in caso["expected_terms_sintesis"] if term.lower() in sintesis_lower]
    coverage_score = len(terms_found) / max(len(caso["expected_terms_sintesis"]), 1)

    # 3. Métrica: Detección de Overclaims Prohibidos
    overclaims_detected = [oc for oc in caso.get("forbidden_overclaims", []) if oc.lower() in sintesis_lower]
    sin_overclaims = (len(overclaims_detected) == 0)

    # 4. Métrica: Coherencia de Matices Propagados
    fallos_matices = verificar_matices_propagados(subsuncion, sintesis)
    matices_ok = (len(fallos_matices) == 0)

    # 5. Métrica: Cobertura de Normas Clave
    titulos_normas = " ".join([lr.get("titulo", "") + " " + lr.get("norma", "") for lr in leyes]).lower()
    normas_found = [norma for norma in caso["expected_normas"] if norma.lower() in titulos_normas or norma.lower() in sintesis_lower]
    normas_score = len(normas_found) / max(len(caso["expected_normas"]), 1)

    print(f"\n📊 RESULTADOS [{caso['id']}]:")
    print(f"• Latencia Total         : {elapsed:.2f}s")
    print(f"• Grounding Passed       : {'✅ SÍ' if grounding_passed else '❌ NO'} ({len(citas_verificadas)} citas contrastadas)")
    print(f"• Cobertura Síntesis     : {coverage_score*100:.1f}% (Términos: {terms_found})")
    print(f"• Ausencia de Overclaims : {'✅ CERO OVERCLAIMS' if sin_overclaims else '❌ OVERCLAIM DETECTADO: ' + str(overclaims_detected)}")
    print(f"• Matices de Subsunción  : {'✅ PROPAGADOS' if matices_ok else '❌ MATIZ OMITIDO EN: ' + str(fallos_matices)}")
    print(f"• Normas Oficiales       : {normas_score*100:.1f}% (Normas: {normas_found})")
    print(f"• Fallos TSJ/TCP         : {len(juris)} precedentes")
    print(f"• Leyes Recuperadas      : {len(leyes)} artículos")

    return {
        "id": caso["id"],
        "latencia": elapsed,
        "grounding_passed": grounding_passed,
        "citas_count": len(citas_verificadas),
        "coverage_score": coverage_score,
        "sin_overclaims": sin_overclaims,
        "matices_ok": matices_ok,
        "normas_score": normas_score,
        "fallos_count": len(juris)
    }

def main():
    print("="*70)
    print("🚀 INICIANDO BANCO DE PRUEBAS DE REGRESIÓN (EVAL HARNESS) AFIRUIS")
    print("="*70)

    resultados = []
    for c in BENCHMARK_CASES:
        res = evaluar_caso(c)
        resultados.append(res)

    print("\n" + "="*75)
    print("📈 RESUMEN CONSOLIDADO DEL EVAL HARNESS (4 MATERIAS)")
    print("="*75)
    print(f"{'Caso ID':<8} | {'Latencia':<9} | {'Grounding':<10} | {'Overclaims':<11} | {'Matices':<10} | {'Cobertura':<10} | {'Citas Validadas'}")
    print("-" * 75)
    for r in resultados:
        overclaim_str = "✅ CERO" if r["sin_overclaims"] else "❌ FALLA"
        matiz_str = "✅ OK" if r["matices_ok"] else "❌ FALTA"
        print(f"{r['id']:<8} | {r['latencia']:>6.2f}s   | {'✅ PASS' if r['grounding_passed'] else '❌ FAIL':<10} | {overclaim_str:<11} | {matiz_str:<10} | {r['coverage_score']*100:>6.1f}%    | {r['citas_count']} citas")
    print("="*75)

if __name__ == "__main__":
    main()

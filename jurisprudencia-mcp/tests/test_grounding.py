"""
Tests unitarios determinísticos offline para grounding_check_node y _extract_res_key.
"""

import os
import sys
import unittest

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from langchain_core.messages import AIMessage

from src.nodes.grounding_node import _extract_res_key, grounding_check_node
from src.schemas import AnalisisFallo, RatioDecidendi


class TestGroundingNode(unittest.TestCase):
    """Pruebas determinísticas de verificación de citas sin dependencias de LLM ni BD."""

    def test_extract_res_key_normalizes_formats(self):
        self.assertEqual(_extract_res_key("AS/0097/2020"), (97, 2020))
        self.assertEqual(_extract_res_key("Auto Supremo 97/2020"), (97, 2020))
        self.assertEqual(_extract_res_key("SCP 0001/2019-CDP"), (1, 2019))
        self.assertEqual(_extract_res_key("SC 0450/2011-R"), (450, 2011))
        self.assertIsNone(_extract_res_key(""))
        self.assertIsNone(_extract_res_key(None))
        self.assertIsNone(_extract_res_key("sin numero"))

    def test_valid_citations_verified_with_official_links(self):
        state = {
            "sintesis": (
                "Conforme al Auto Supremo 97/2020 y la SCP 0001/2019-CDP, "
                "el despido indirecto exige intimación formal previa."
            ),
            "jurisprudencia_results": [
                {
                    "nro_resolucion": "AS/0097/2020",
                    "id_origen": 32424,
                    "link_oficial": "/api/v1/jurisprudencia/render?id=AS/0097/2020",
                },
                {
                    "nro_resolucion": "SCP 0001/2019-CDP",
                    "id_origen": 99123,
                    "link_oficial": "https://jurisprudencia.tcpbolivia.bo/Fichas/Ficha/99123",
                },
            ],
            "analisis_estructurado": [],
            "leyes_results": [
                {
                    "titulo": "Bolivia: Ley General del Trabajo, 8 de diciembre de 1942",
                    "url": "https://www.lexivox.org/norms/BO-L-19421208.html",
                }
            ],
        }

        result = grounding_check_node(state)

        self.assertTrue(result["grounding_passed"])
        self.assertEqual(len(result["verified_citations"]), 2)
        self.assertEqual(result["verified_citations"][0]["estado"], "VERIFICADA")
        self.assertEqual(result["verified_citations"][0]["id_origen"], 32424)
        self.assertEqual(
            result["verified_citations"][1]["link"],
            "https://jurisprudencia.tcpbolivia.bo/Fichas/Ficha/99123",
        )
        self.assertIn("Portal TSJ", result["final_answer"])
        self.assertIn("Portal TCP", result["final_answer"])
        self.assertIn("*(ID TSJ: #32424)*", result["final_answer"])
        self.assertIn("*(ID TCP: #99123)*", result["final_answer"])
        self.assertIn("https://www.lexivox.org/norms/BO-L-19421208.html", result["final_answer"])
        self.assertNotIn("Advertencia de Grounding", result["final_answer"])
        self.assertEqual(len(result["messages"]), 1)
        self.assertIsInstance(result["messages"][0], AIMessage)

    def test_detects_hallucinated_citations(self):
        state = {
            "sintesis": (
                "Según AS/0097/2020 y el Auto Supremo 9999/2025, además de SCP 0888/2024-S2, "
                "corresponde casar el auto de vista."
            ),
            "jurisprudencia_results": [
                {
                    "nro_resolucion": "AS/0097/2020",
                    "id_origen": 32424,
                    "link_oficial": "/api/v1/jurisprudencia/render?id=AS/0097/2020",
                }
            ],
            "analisis_estructurado": [],
            "leyes_results": [],
        }

        result = grounding_check_node(state)

        self.assertFalse(result["grounding_passed"])
        self.assertEqual(len(result["verified_citations"]), 1)
        self.assertIn("Advertencia de Grounding", result["final_answer"])
        self.assertIn("Auto Supremo 9999/2025", result["final_answer"])
        self.assertIn("SCP 0888/2024-S2", result["final_answer"])

    def test_state_without_jurisprudence_or_citations(self):
        state = {
            "sintesis": "Análisis normativo basado exclusivamente en el Código Civil.",
            "jurisprudencia_results": [],
            "analisis_estructurado": [],
            "leyes_results": [
                {
                    "titulo": "Buscar normas en Lexivox",
                    "url": "https://www.lexivox.org/search?q=civil",
                },
                {
                    "titulo": "Bolivia: Código Civil, 6 de agosto de 1975",
                    "url": "https://www.lexivox.org/norms/BO-COD-DL12760.html",
                },
            ],
        }

        result = grounding_check_node(state)

        self.assertTrue(result["grounding_passed"])
        self.assertEqual(result["verified_citations"], [])
        self.assertIn(
            "No se requirieron o no se citaron números específicos de resoluciones.",
            result["final_answer"],
        )
        self.assertIn("BO-COD-DL12760.html", result["final_answer"])
        self.assertNotIn("Buscar normas en Lexivox", result["final_answer"])

    def test_verifies_citations_from_analisis_estructurado_and_related_cases(self):
        analisis = AnalisisFallo(
            tribunal="Tribunal Supremo de Justicia - Sala Civil",
            tipo_numero_resolucion="AS/0355/2020",
            fecha="2020-09-14",
            magistrado="No especificado",
            partes_materia="A vs B | Civil",
            tesis_juridica_central="La usucapión exige posesión continuada.",
            problema_juridico="¿Procede sumar posesiones?",
            ratio_decidendi=RatioDecidendi(argumento="Procede la accesión de posesiones."),
            decision="Infundado",
            fallos_relacionados=["AS/0120/2018"],
            nro_resolucion_fuente="AS/0355/2020",
        )
        state = {
            "sintesis": "Conforme a AS/0355/2020 y AS/0120/2018, procede la accesión de posesiones.",
            "jurisprudencia_results": [],
            "analisis_estructurado": [analisis],
            "leyes_results": [],
        }

        result = grounding_check_node(state)

        self.assertTrue(result["grounding_passed"])
        self.assertEqual(len(result["verified_citations"]), 2)
        self.assertIn("/api/v1/jurisprudencia/render?id=AS/0355/2020", result["final_answer"])
        self.assertIn("/api/v1/jurisprudencia/render?id=AS/0120/2018", result["final_answer"])


if __name__ == "__main__":
    unittest.main()

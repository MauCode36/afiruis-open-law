"""
Tests unitarios offline para src/config.py, Tier 1 Regex en router_node y esquemas Pydantic.
"""

import importlib
import os
import sys
import unittest
from unittest.mock import MagicMock, patch

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from pydantic import ValidationError

import src.config as config
from src.api.schemas import ChatRequest, JurisprudenciaSearchRequest, LeyesSearchRequest
from src.nodes.router_node import RouterDecision, router_node
from src.schemas import AnalisisFallo, ConciliacionFactica, RatioDecidendi


class TestConfigAndEnv(unittest.TestCase):
    """Pruebas de resolución de variables de entorno por nodo y configuración segura."""

    def test_get_node_env_exact_short_and_alias(self):
        env = {
            "LLM_MODEL_CONTEXT_NODE": "gpt-4o-mini",
            "LLM_MODEL_ROUTER": "claude-haiku-4-5",
            "LLM_MODEL_ESTRUCTURACION": "deepseek-chat",
        }
        with patch.dict(os.environ, env, clear=False):
            self.assertEqual(config._get_node_env("LLM_MODEL", "context_node"), "gpt-4o-mini")
            self.assertEqual(config._get_node_env("LLM_MODEL", "router_node"), "claude-haiku-4-5")
            self.assertEqual(
                config._get_node_env("LLM_MODEL", "estructuracion_jurisprudencia"),
                "deepseek-chat",
            )
            self.assertIsNone(config._get_node_env("LLM_MODEL", "inexistente_node"))
            self.assertIsNone(config._get_node_env("LLM_MODEL", ""))

    def test_defaults_when_env_not_set(self):
        clean_env = {k: v for k, v in os.environ.items() if k not in {"LLM_MODEL", "CORS_ORIGINS"}}
        with patch.dict(os.environ, clean_env, clear=True):
            # Evitar que load_dotenv sobreescriba desde .env local durante este test
            with patch("dotenv.load_dotenv", return_value=False):
                reloaded = importlib.reload(config)
                self.assertEqual(reloaded.LLM_MODEL, "gpt-4o-mini")
                self.assertEqual(
                    reloaded.CORS_ORIGINS,
                    ["http://localhost:5173", "http://localhost:3000"],
                )
        # Restaurar módulo config con la configuración original del entorno
        importlib.reload(config)


class TestRouterTier1AndTier2(unittest.TestCase):
    """Pruebas determinísticas de Tier 1 Regex y fallback de Tier 2 en router_node."""

    @patch("src.nodes.router_node.get_llm")
    def test_tier1_saludo_routes_to_conversacion_without_llm(self, mock_get_llm):
        for query in ["hola", "Hola!", "buenos dias", "gracias", "Ayuda"]:
            with self.subTest(query=query):
                result = router_node({"query": query, "contextualized_query": query})
                self.assertEqual(result, {"selected_nodes": ["conversacion_node"]})
        mock_get_llm.assert_not_called()

    @patch("src.nodes.router_node.get_llm")
    def test_tier1_solo_resolucion_routes_to_jurisprudencia_without_llm(self, mock_get_llm):
        for query in ["AS/0097/2020", "Auto Supremo 355/2020", "SCP 0001/2019-CDP"]:
            with self.subTest(query=query):
                result = router_node({"query": query, "contextualized_query": query})
                self.assertEqual(result, {"selected_nodes": ["jurisprudencia_node"]})
        mock_get_llm.assert_not_called()

    @patch("src.nodes.router_node.get_structured_llm")
    @patch("src.nodes.router_node.get_llm")
    def test_tier2_invokes_structured_llm_and_falls_back_on_error(
        self, mock_get_llm, mock_get_structured_llm
    ):
        mock_structured = MagicMock()
        mock_structured.invoke.return_value = RouterDecision(
            selected_nodes=["jurisprudencia_node", "leyes_node"]
        )
        mock_get_structured_llm.return_value = mock_structured

        result = router_node(
            {"query": "Requisitos de la usucapión decenal en Bolivia", "contextualized_query": ""}
        )
        self.assertEqual(result, {"selected_nodes": ["jurisprudencia_node", "leyes_node"]})
        mock_get_llm.assert_called_once()

        # Si el LLM falla, debe hacer fallback seguro a ambos nodos de investigación
        mock_structured.invoke.side_effect = RuntimeError("API offline")
        fallback = router_node({"contextualized_query": "Consulta sobre despido indirecto"})
        self.assertEqual(fallback, {"selected_nodes": ["jurisprudencia_node", "leyes_node"]})


class TestPydanticSchemas(unittest.TestCase):
    """Pruebas de validación y coerción de esquemas Pydantic de dominio y API."""

    def test_analisis_fallo_coerces_lists_and_optional_fields(self):
        fallo = AnalisisFallo(
            tribunal="TSJ - Sala Social",
            tipo_numero_resolucion="AS/0097/2020",
            fecha="2020-02-10",
            magistrado="Dr. Ejemplo",
            partes_materia="Juan vs Empresa | Social",
            tesis_juridica_central="Tesis de prueba",
            problema_juridico="Problema de prueba",
            ratio_decidendi=RatioDecidendi(argumento="Argumento", desglose=None),
            conciliacion_factica=ConciliacionFactica(
                hay_discrepancia=True,
                regla_abstracta_maxima="15 días",
                hechos_juzgados_reales="6 meses de impago",
                matiz_reconciliacion="Diferencia entre causal y hecho concreto",
            ),
            decision="Infundado",
            normas_aplicadas="Art. 13 LGT",
            fallos_relacionados=None,
            nro_resolucion_fuente="AS/0097/2020",
        )
        self.assertEqual(fallo.ratio_decidendi.desglose, [])
        self.assertEqual(fallo.normas_aplicadas, ["Art. 13 LGT"])
        self.assertEqual(fallo.fallos_relacionados, [])
        self.assertTrue(fallo.conciliacion_factica.hay_discrepancia)

    def test_api_request_schemas_validation(self):
        req = ChatRequest(query="¿Qué es la anticresis?", session_id="s1", materia="Civil")
        self.assertEqual(req.materia, "Civil")

        with self.assertRaises(ValidationError):
            ChatRequest(query="")

        with self.assertRaises(ValidationError):
            JurisprudenciaSearchRequest(query="usucapion", limit=25)

        with self.assertRaises(ValidationError):
            LeyesSearchRequest(query="codigo civil", top_k=0)


if __name__ == "__main__":
    unittest.main()

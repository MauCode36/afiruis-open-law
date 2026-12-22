"""
Tests de contrato HTTP y SSE para FastAPI (src/api/app.py) totalmente offline.
"""

import os
import sys
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from src.api.app import app
from src.api.schemas import ChatResponse, VerifiedCitation


class TestApiContracts(unittest.TestCase):
    """Pruebas de contratos REST y Streaming SSE usando TestClient con mocks."""

    def setUp(self):
        self.client = TestClient(app)

    @patch("src.api.routes.check_db_connection", return_value=True)
    def test_health_ok(self, mock_db):
        resp = self.client.get("/api/v1/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "ok")
        self.assertTrue(data["database_connected"])
        self.assertIn("llm_provider", data)
        self.assertIn("llm_model", data)
        self.assertIn("embedding_model", data)
        self.assertIn("grounding_check_node", data["registered_nodes"])
        mock_db.assert_called_once()

    @patch("src.api.routes.check_db_connection", return_value=False)
    def test_health_degraded_when_db_unreachable(self, mock_db):
        resp = self.client.get("/api/v1/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "degraded")
        self.assertFalse(data["database_connected"])
        mock_db.assert_called_once()

    @patch("src.api.routes.run_afiruis_sync")
    def test_chat_sync_returns_chat_response(self, mock_run_sync):
        mock_run_sync.return_value = ChatResponse(
            session_id="test_sess_1",
            query="Requisitos de la anticresis",
            contextualized_query="Requisitos legales de validez de la anticresis en Bolivia",
            selected_nodes=["jurisprudencia_node", "leyes_node"],
            final_answer="Debe otorgarse mediante escritura pública (Art. 1429 CC).",
            grounding_passed=True,
            verified_citations=[
                VerifiedCitation(
                    cita="AS/0097/2020",
                    estado="VERIFICADA",
                    link="/api/v1/jurisprudencia/render?id=AS/0097/2020",
                )
            ],
            jurisprudencia_count=1,
            analisis_estructurado_count=1,
            leyes_count=1,
            node_durations={"router_node": 0.1},
            errors=[],
            execution_time_seconds=0.42,
        )

        resp = self.client.post(
            "/api/v1/chat",
            json={
                "query": "Requisitos de la anticresis",
                "session_id": "test_sess_1",
                "materia": "Civil",
            },
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["session_id"], "test_sess_1")
        self.assertTrue(body["grounding_passed"])
        self.assertEqual(len(body["verified_citations"]), 1)
        self.assertEqual(body["verified_citations"][0]["cita"], "AS/0097/2020")
        mock_run_sync.assert_called_once_with(
            query="Requisitos de la anticresis",
            session_id="test_sess_1",
            materia="Civil",
        )

    def test_chat_empty_query_returns_422(self):
        resp = self.client.post("/api/v1/chat", json={"query": ""})
        self.assertEqual(resp.status_code, 422)

    @patch("src.api.routes.astream_afiruis_events")
    def test_chat_stream_sse_contract(self, mock_astream):
        async def fake_sse_generator(query, session_id=None, materia=None):
            yield 'event: session\ndata: {"session_id": "sse_1"}\n\n'
            yield 'event: token\ndata: {"token": "Hola", "node": "conversacion_node"}\n\n'
            yield 'event: done\ndata: {"final_answer": "Hola", "grounding_passed": true}\n\n'

        mock_astream.side_effect = fake_sse_generator

        with self.client.stream(
            "POST",
            "/api/v1/chat/stream",
            json={"query": "hola", "session_id": "sse_1"},
        ) as resp:
            self.assertEqual(resp.status_code, 200)
            self.assertTrue(resp.headers["content-type"].startswith("text/event-stream"))
            text = "".join(resp.iter_text())

        self.assertIn("event: session", text)
        self.assertIn("event: token", text)
        self.assertIn("event: done", text)
        mock_astream.assert_called_once_with(
            query="hola",
            session_id="sse_1",
            materia=None,
        )


if __name__ == "__main__":
    unittest.main()

"""
Definición del Estado Compartido del Grafo en LangGraph con Memoria Multi-turno.
"""

import operator
from typing import Annotated, Any, Dict, List, Optional, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages

from src.schemas import AnalisisFallo


class LegalGraphState(TypedDict):
    """Estado compartido entre todos los nodos del grafo de asistencia legal AFIRUIS."""
    # Historial de conversación limpio y persistido
    messages: Annotated[List[AnyMessage], add_messages]

    # Consulta actual y consulta contextualizada para búsqueda
    query: str                                     # Consulta cruda actual del usuario
    contextualized_query: str                      # Consulta reformulada con el contexto histórico
    materia_filter: Optional[str]                  # Filtro procesal opcional (Civil, Penal, Social, etc.)

    # Array dinámico de nodos seleccionados por el router
    selected_nodes: List[str]                      # ej: ['conversacion_node'], ['jurisprudencia_node', 'leyes_node']

    # Resultados acumulados (con operador add para ejecución concurrente)
    jurisprudencia_results: Annotated[List[Dict[str, Any]], operator.add]
    analisis_estructurado: Annotated[List[AnalisisFallo], operator.add]
    leyes_results: Annotated[List[Dict[str, Any]], operator.add]
    subsuncion_analisis: Optional[List[Dict[str, Any]]] # Análisis de encaje fáctico y matices obligatorios
    fuentes_sustantivas_directas: Optional[List[Dict[str, Any]]] # Normas y precedentes que configuran la causal de fondo
    fuentes_consecuencia_procesal: Optional[List[Dict[str, Any]]] # Normas de trámite previo, finiquito o liquidación posterior

    sintesis: str                                  # Respuesta borrador redactada por el LLM
    grounding_passed: bool                         # True si todas las citas son válidas
    verified_citations: List[Dict[str, str]]       # Lista de citas verificadas y links oficiales
    final_answer: str                              # Respuesta final lista para el usuario
    errors: Annotated[List[str], operator.add]     # Registro de errores no bloqueantes

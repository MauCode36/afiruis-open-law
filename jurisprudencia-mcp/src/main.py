#!/usr/bin/env python3
"""
Punto de entrada interactivo y CLI para AFIRUIS (Asistente Legal de Bolivia).
Soporta sesiones con memoria multi-turno (thread_id) y seguimiento de contexto.
"""

import argparse
import sys
import time
import uuid
from pathlib import Path

# Configurar encoding UTF-8 en consola de Windows
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass

# Asegurar que la raíz del proyecto esté en sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from langchain_core.messages import HumanMessage

from src.graph import legal_assistant_app


def print_banner():
    print("=" * 80)
    print("[+] AFIRUIS - ASISTENTE JURÍDICO MULTIAGENTE CON MEMORIA (BOLIVIA)")
    print("=" * 80)
    print("  * Memoria de Diálogo:      Activa (Checkpointer en LangGraph con thread_id)")
    print("  * Motor de Jurisprudencia: PostgreSQL 16 + pgvector (85.965 Fichas HNSW 1536d + BM25)")
    print("  * Motor de Legislación:    Búsqueda y extracción web en Lexivox.org")
    print("  * Grounding:               Verificación determinística de citas activa")
    print("=" * 80 + "\n")

def run_query(query: str, materia: str = None, session_id: str = None):
    if not session_id:
        session_id = f"session_{uuid.uuid4().hex[:8]}"

    config = {"configurable": {"thread_id": session_id}}

    print(f"\n🔎 PROCESANDO CONSULTA: \"{query}\"")
    if materia:
        print(f"📁 Materia sugerida:     {materia}")
    print(f"🧵 Hilo de Sesión:       {session_id}")
    print("-" * 80)

    start_time = time.time()

    inputs = {
        "query": query,
        "messages": [HumanMessage(content=query)],
        "materia_filter": materia,
        "selected_nodes": [],
        "jurisprudencia_results": [],
        "analisis_estructurado": [],
        "leyes_results": [],
        "errors": []
    }

    try:
        final_state = legal_assistant_app.invoke(inputs, config=config)
        elapsed = time.time() - start_time

        ctx_query = final_state.get("contextualized_query")
        if ctx_query and ctx_query != query:
            print(f"💡 Contexto aplicado:    \"{ctx_query}\"")

        nodes = final_state.get("selected_nodes", [])
        print(f"⚡ Nodos ejecutados:     {nodes}")
        print(f"⏱️ Tiempo de respuesta:   {elapsed:.2f} segundos\n")
        print("=" * 80)
        print("RESULTADO DEL ASISTENTE JURÍDICO")
        print("=" * 80)
        print(final_state.get("final_answer", "No se generó respuesta."))
        print("\n" + "=" * 80)

        if final_state.get("errors"):
            print(f"⚠️ Avisos durante la ejecución: {final_state['errors']}")

        return session_id
    except Exception as e:
        print(f"\n❌ Error al ejecutar el grafo: {str(e)}")
        return session_id

def interactive_mode():
    print_banner()
    session_id = f"abogado_session_{uuid.uuid4().hex[:6]}"
    print(f"Iniciando sesión con memoria: [{session_id}]")
    print("Escribe tu consulta jurídica (o 'salir' para terminar, 'nueva' para reiniciar memoria):\n")

    while True:
        try:
            user_input = input("\nAbogado > ").strip()
            if not user_input:
                continue
            if user_input.lower() in ["salir", "exit", "quit", "q"]:
                print("¡Hasta pronto!")
                break
            if user_input.lower() in ["nueva", "nuevo", "reset", "clear"]:
                session_id = f"abogado_session_{uuid.uuid4().hex[:6]}"
                print(f"🔄 Memoria reiniciada. Nueva sesión: [{session_id}]")
                continue

            run_query(user_input, session_id=session_id)
        except (KeyboardInterrupt, EOFError):
            print("\n¡Sesión finalizada!")
            break

def main():
    parser = argparse.ArgumentParser(description="AFIRUIS: Asistente Jurídico de Bolivia con Memoria")
    parser.add_argument("--query", "-q", type=str, help="Consulta jurídica directa")
    parser.add_argument("--materia", "-m", type=str, default=None, help="Filtro opcional de materia (Civil, Penal, Social)")
    parser.add_argument("--session", "-s", type=str, default=None, help="ID de sesión para persistencia")
    args = parser.parse_args()

    if args.query:
        print_banner()
        run_query(args.query, args.materia, session_id=args.session)
    else:
        interactive_mode()

if __name__ == "__main__":
    main()

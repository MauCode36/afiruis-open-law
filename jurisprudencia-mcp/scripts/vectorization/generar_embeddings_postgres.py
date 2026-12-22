#!/usr/bin/env python3
"""
Script de Vectorización por Lotes (Embeddings) para PostgreSQL con pgvector.
Lee chunks con 'embedding IS NULL', envía peticiones batch a la API local
(LM Studio / vLLM / Ollama), recorta a 1536 dimensiones con normalización L2
y actualiza la base de datos de manera reanudable e idempotente.
"""

import argparse
import json
import os
import signal
import sys
import time
import urllib.request
import urllib.error
import numpy as np
import psycopg
from pgvector.psycopg import register_vector

DEFAULT_DB_URI = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5434/jurisprudencia_db")
DEFAULT_ENDPOINT = "http://127.0.0.1:1234/v1/embeddings"
DEFAULT_MODEL = "text-embedding-qwen3-embedding-4b"
DEFAULT_TARGET_DIM = 1536

# Manejo de parada limpia con Ctrl+C
keep_running = True
def signal_handler(sig, frame):
    global keep_running
    print("\n[INFO] Solicitud de detención recibida. Finalizando lote actual y guardando progreso...")
    keep_running = False

signal.signal(signal.SIGINT, signal_handler)

def get_embeddings_batch(texts: list, endpoint: str, model: str, max_retries: int = 3) -> list:
    """Envía un lote de textos al endpoint local de embeddings con reintentos."""
    payload = {
        "model": model,
        "input": texts
    }
    data_bytes = json.dumps(payload).encode("utf-8")
    
    for attempt in range(1, max_retries + 1):
        try:
            req = urllib.request.Request(
                endpoint,
                data=data_bytes,
                headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=60) as resp:
                result = json.loads(resp.read().decode("utf-8"))
                # Ordenar por el índice original por si la API los devuelve desordenados
                items = result.get("data", [])
                items.sort(key=lambda x: x.get("index", 0))
                return [item["embedding"] for item in items]
        except Exception as e:
            if attempt == max_retries:
                raise e
            time.sleep(2 * attempt)
            
    return []

def process_vector_1536(raw_vec: list, target_dim: int = 1536) -> np.ndarray:
    """Aplica Matryoshka Representation Learning (corte a target_dim) y normalización L2."""
    vec = np.array(raw_vec[:target_dim], dtype=np.float32)
    norm = np.linalg.norm(vec)
    if norm > 0:
        vec = vec / norm
    return vec

def main():
    parser = argparse.ArgumentParser(description="Generador de embeddings hacia PostgreSQL")
    parser.add_argument("--batch-size", type=int, default=32, help="Cantidad de chunks por lote (default: 32)")
    parser.add_argument("--limit", type=int, default=None, help="Límite máximo de chunks a procesar en esta ejecución")
    parser.add_argument("--endpoint", type=str, default=DEFAULT_ENDPOINT, help="URL de la API de embeddings")
    parser.add_argument("--model", type=str, default=DEFAULT_MODEL, help="Nombre del modelo de embeddings")
    parser.add_argument("--dim", type=int, default=DEFAULT_TARGET_DIM, help="Dimensión objetivo (default: 1536)")
    parser.add_argument("--db-uri", type=str, default=DEFAULT_DB_URI, help="URI de conexión a PostgreSQL")
    args = parser.parse_args()

    print("=" * 80)
    print("INICIANDO PROCESO DE VECTORIZACIÓN (PGVECTOR - 1536 DIMS)")
    print("=" * 80)
    print(f"Endpoint API:     {args.endpoint}")
    print(f"Modelo:           {args.model}")
    print(f"Dimensión Salida: {args.dim}")
    print(f"Tamaño de Lote:   {args.batch_size} chunks/req")
    if args.limit:
        print(f"Límite Máximo:    {args.limit:,} chunks")
    print("-" * 80)

    with psycopg.connect(args.db_uri) as conn:
        register_vector(conn)
        with conn.cursor() as cur:
            # Contar chunks pendientes
            cur.execute("SELECT COUNT(*) FROM chunks WHERE embedding IS NULL;")
            total_pending = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM chunks WHERE embedding IS NOT NULL;")
            total_already_embedded = cur.fetchone()[0]
            
            print(f"Chunks ya vectorizados en BD: {total_already_embedded:,}")
            print(f"Chunks pendientes por vectorizar: {total_pending:,}\n")
            
            if total_pending == 0:
                print("Todos los chunks ya tienen sus embeddings generados. ¡Nada por hacer!")
                return
                
            total_to_process = min(total_pending, args.limit) if args.limit else total_pending
            processed_count = 0
            start_time = time.time()

            update_sql = """
                UPDATE chunks AS c
                SET embedding = v.emb
                FROM (VALUES %s) AS v(id, emb)
                WHERE c.id = v.id;
            """

            while keep_running and processed_count < total_to_process:
                current_batch_size = min(args.batch_size, total_to_process - processed_count)
                
                # Obtener lote de chunks pendientes
                cur.execute("""
                    SELECT id, texto
                    FROM chunks
                    WHERE embedding IS NULL
                    ORDER BY id
                    LIMIT %s;
                """, (current_batch_size,))
                
                rows = cur.fetchall()
                if not rows:
                    break
                    
                chunk_ids = [r[0] for r in rows]
                chunk_texts = [r[1][:6000] for r in rows] # Limitar a 6000 chars para evitar overflow
                
                # 1. Obtener embeddings de la API
                t_req_start = time.time()
                raw_vectors = get_embeddings_batch(chunk_texts, args.endpoint, args.model)
                t_req = time.time() - t_req_start
                
                if len(raw_vectors) != len(chunk_ids):
                    print(f"[ERROR] Discrepancia en cantidad de vectores devueltos ({len(raw_vectors)} vs {len(chunk_ids)})")
                    continue
                    
                # 2. Procesar a 1536 dimensiones con normalización L2
                processed_vectors = [process_vector_1536(v, args.dim) for v in raw_vectors]
                
                # 3. Guardar en PostgreSQL
                update_values = list(zip(chunk_ids, processed_vectors))
                cur.executemany("UPDATE chunks SET embedding = %s WHERE id = %s;", 
                               [(v, c_id) for c_id, v in update_values])
                conn.commit()
                
                processed_count += len(chunk_ids)
                elapsed = time.time() - start_time
                rate = processed_count / elapsed if elapsed > 0 else 0
                remaining_time = (total_to_process - processed_count) / rate if rate > 0 else 0
                
                # Mostrar barra de progreso y estadísticas
                pct = (processed_count / total_to_process) * 100
                mins_left = remaining_time / 60
                print(f"Progreso: {processed_count:,}/{total_to_process:,} ({pct:.1f}%) | "
                      f"Velocidad: {rate:.1f} chunks/s | "
                      f"ETA: {mins_left:.1f} min | "
                      f"Lote: {len(chunk_ids)} en {t_req:.2f}s", flush=True)

    total_elapsed = time.time() - start_time
    print("\n" + "=" * 80)
    print("PROCESO DE VECTORIZACIÓN FINALIZADO")
    print("=" * 80)
    print(f"Chunks procesados en esta sesión: {processed_count:,}")
    print(f"Tiempo Total: {total_elapsed:.2f} segundos")
    if processed_count > 0:
        print(f"Velocidad Promedio: {processed_count / total_elapsed:.1f} chunks/segundo")

if __name__ == "__main__":
    main()

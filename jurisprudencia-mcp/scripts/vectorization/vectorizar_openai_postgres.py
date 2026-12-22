#!/usr/bin/env python3
"""
Script de Vectorización Masiva con la API de OpenAI (text-embedding-3-small, 1536 dims).
Actualiza la tabla 'chunks' en PostgreSQL de manera concurrente, idempotente y reanudable.
"""

import argparse
import json
import os
import signal
import sys
import time
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import psycopg
from pgvector.psycopg import register_vector

DEFAULT_DB_URI = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5434/jurisprudencia_db")
OPENAI_ENDPOINT = "https://api.openai.com/v1/embeddings"
MODEL_NAME = "text-embedding-3-small"
TARGET_DIM = 1536

def load_env_key() -> str:
    """Carga la API key desde .env o variable de entorno."""
    key = os.getenv("OPENAI_API_KEY")
    if key:
        return key.strip()
    env_path = Path(__file__).resolve().parent.parent.parent / ".env"
    if not env_path.exists():
        env_path = Path(".env")
    if env_path.exists():
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("OPENAI_API_KEY="):
                    return line.strip().split("=", 1)[1].strip()
    return ""

keep_running = True
def signal_handler(sig, frame):
    global keep_running
    print("\n[INFO] Solicitud de detención recibida. Finalizando los lotes en curso y guardando progreso...")
    keep_running = False

signal.signal(signal.SIGINT, signal_handler)

def get_openai_embeddings_batch(texts: list, api_key: str, max_retries: int = 5) -> tuple:
    """Envía un lote de textos a OpenAI con reintentos y backoff exponencial."""
    payload = {
        "model": MODEL_NAME,
        "input": texts
    }
    data_bytes = json.dumps(payload).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}"
    }
    
    for attempt in range(1, max_retries + 1):
        try:
            req = urllib.request.Request(OPENAI_ENDPOINT, data=data_bytes, headers=headers)
            with urllib.request.urlopen(req, timeout=45) as resp:
                result = json.loads(resp.read().decode("utf-8"))
                items = result.get("data", [])
                items.sort(key=lambda x: x.get("index", 0))
                tokens = result.get("usage", {}).get("total_tokens", 0)
                vectors = [item["embedding"] for item in items]
                return vectors, tokens
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="ignore")
            if e.code == 429: # Rate limit
                sleep_time = attempt * 3
                print(f"[Rate Limit 429] Esperando {sleep_time}s...")
                time.sleep(sleep_time)
            elif attempt == max_retries:
                raise Exception(f"HTTP {e.code}: {err_body}")
            else:
                time.sleep(2 * attempt)
        except Exception as e:
            if attempt == max_retries:
                raise e
            time.sleep(2 * attempt)
            
    return [], 0

def process_batch(batch_rows: list, api_key: str, db_uri: str) -> tuple:
    """Procesa un lote: llama a OpenAI y hace UPDATE en PostgreSQL."""
    chunk_ids = [r[0] for r in batch_rows]
    chunk_texts = [r[1][:6000] for r in batch_rows]
    
    vectors, tokens = get_openai_embeddings_batch(chunk_texts, api_key)
    if len(vectors) != len(chunk_ids):
        raise ValueError(f"Discrepancia en cantidad de vectores ({len(vectors)} vs {len(chunk_ids)})")
        
    update_data = list(zip(vectors, chunk_ids))
    with psycopg.connect(db_uri) as conn:
        register_vector(conn)
        with conn.cursor() as cur:
            cur.executemany("UPDATE chunks SET embedding = %s WHERE id = %s;", update_data)
            conn.commit()
            
    return len(chunk_ids), tokens

def main():
    parser = argparse.ArgumentParser(description="Vectorizador OpenAI de alta velocidad para PostgreSQL")
    parser.add_argument("--batch-size", type=int, default=256, help="Tamaño de lote por request (default: 256)")
    parser.add_argument("--workers", type=int, default=8, help="Hilos concurrentes a OpenAI (default: 8)")
    parser.add_argument("--origen", type=str, default="ficha", choices=["ficha", "cuerpo_fallo", "all"], 
                        help="Tipo de chunks a vectorizar: 'ficha' (MVP doctrinal, 85k), 'cuerpo_fallo', o 'all'")
    parser.add_argument("--limit", type=int, default=None, help="Límite máximo de chunks a procesar en esta sesión")
    parser.add_argument("--db-uri", type=str, default=DEFAULT_DB_URI, help="URI de PostgreSQL")
    args = parser.parse_args()

    api_key = load_env_key()
    if not api_key:
        print("[ERROR] No se encontró OPENAI_API_KEY en .env ni en variables de entorno.")
        sys.exit(1)

    print("=" * 80)
    print("VECTORIZADOR OPENAI -> PGVECTOR (text-embedding-3-small, 1536 dims)")
    print("=" * 80)
    print(f"Modelo:           {MODEL_NAME} (1536 dims)")
    print(f"Filtro origen:    {args.origen.upper()}")
    print(f"Lote / Hilos:     {args.batch_size} chunks/req | {args.workers} workers concurrentes")
    print(f"PostgreSQL:       {args.db_uri}")
    print("-" * 80)

    # Construir filtro SQL
    where_clause = "WHERE embedding IS NULL"
    if args.origen != "all":
        where_clause += f" AND origen_chunk = '{args.origen}'"

    with psycopg.connect(args.db_uri) as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT COUNT(*) FROM chunks {where_clause};")
            total_pending = cur.fetchone()[0]
            
            cur.execute("SELECT COUNT(*) FROM chunks WHERE embedding IS NOT NULL;")
            already_done = cur.fetchone()[0]
            
            print(f"Chunks ya vectorizados en BD: {already_done:,}")
            print(f"Chunks pendientes para '{args.origen}': {total_pending:,}\n")
            
            if total_pending == 0:
                print(f"¡Todos los chunks de tipo '{args.origen}' ya están vectorizados!")
                return

    total_to_process = min(total_pending, args.limit) if args.limit else total_pending
    print(f"Objetivo de esta sesión: {total_to_process:,} chunks\n", flush=True)

    start_time = time.time()
    total_processed = 0
    total_tokens_used = 0
    
    # Obtener IDs y textos en bloques grandes para alimentar a los workers
    fetch_chunk_size = args.batch_size * args.workers * 2
    
    with psycopg.connect(args.db_uri) as conn:
        with conn.cursor() as cur:
            while keep_running and total_processed < total_to_process:
                fetch_limit = min(fetch_chunk_size, total_to_process - total_processed)
                cur.execute(f"""
                    SELECT id, texto
                    FROM chunks
                    {where_clause}
                    ORDER BY id
                    LIMIT %s;
                """, (fetch_limit,))
                
                all_rows = cur.fetchall()
                if not all_rows:
                    break
                    
                # Dividir en sub-lotes para los workers
                batches = [all_rows[i:i + args.batch_size] for i in range(0, len(all_rows), args.batch_size)]
                
                with ThreadPoolExecutor(max_workers=args.workers) as executor:
                    futures = [executor.submit(process_batch, b, api_key, args.db_uri) for b in batches]
                    for fut in as_completed(futures):
                        if not keep_running:
                            break
                        try:
                            count, tokens = fut.result()
                            total_processed += count
                            total_tokens_used += tokens
                            
                            elapsed = time.time() - start_time
                            rate = total_processed / elapsed if elapsed > 0 else 0
                            remaining = (total_to_process - total_processed) / rate if rate > 0 else 0
                            pct = (total_processed / total_to_process) * 100
                            cost_usd = (total_tokens_used / 1_000_000) * 0.02
                            
                            print(f"Progreso: {total_processed:,}/{total_to_process:,} ({pct:.1f}%) | "
                                  f"Velocidad: {rate:.1f} ch/s | "
                                  f"Tokens: {total_tokens_used:,} (~${cost_usd:.4f} USD) | "
                                  f"ETA: {remaining/60:.1f} min", flush=True)
                        except Exception as e:
                            print(f"[ERROR en worker]: {e}")

    total_time = time.time() - start_time
    cost_final = (total_tokens_used / 1_000_000) * 0.02
    print("\n" + "=" * 80)
    print("RESUMEN DE VECTORIZACIÓN CON OPENAI")
    print("=" * 80)
    print(f"Chunks vectorizados en esta sesión: {total_processed:,}")
    print(f"Tokens totales consumidos:          {total_tokens_used:,}")
    print(f"Costo estimado OpenAI:             ${cost_final:.4f} USD")
    print(f"Tiempo Total:                       {total_time:.2f} segundos ({total_processed / total_time:.1f} ch/s)")

if __name__ == "__main__":
    main()

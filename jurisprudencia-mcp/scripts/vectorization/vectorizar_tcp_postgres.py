#!/usr/bin/env python3
"""
Script de Vectorización Masiva para Fichas Doctrinales del TCP (OpenAI text-embedding-3-small).
Vectoriza de forma concurrente, idempotente y reanudable los chunks del Tribunal Constitucional en PostgreSQL.

Uso:
    python scripts/vectorizar_tcp_postgres.py --concurrency 8 --batch-size 100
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
from typing import List, Tuple
import psycopg
from pgvector.psycopg import register_vector

try:
    from tqdm import tqdm
except ImportError:
    tqdm = None

DEFAULT_DB_URI = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5434/jurisprudencia_db")
OPENAI_ENDPOINT = "https://api.openai.com/v1/embeddings"
MODEL_NAME = "text-embedding-3-small"
TARGET_DIM = 1536


def load_env_key() -> str:
    """Carga la API key de OpenAI desde .env o variables de entorno."""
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
    print("\n[!] Solicitud de detención recibida. Finalizando lotes en curso...")
    keep_running = False

signal.signal(signal.SIGINT, signal_handler)


def get_openai_embeddings_batch(texts: List[str], api_key: str, max_retries: int = 7) -> Tuple[List[list], int]:
    """Envía un lote de textos a la API de OpenAI con reintentos y backoff exponencial robusto."""
    payload = {
        "model": MODEL_NAME,
        "input": texts
    }
    data_bytes = json.dumps(payload).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}"
    }

    last_error = None
    for attempt in range(1, max_retries + 1):
        try:
            req = urllib.request.Request(OPENAI_ENDPOINT, data=data_bytes, headers=headers)
            with urllib.request.urlopen(req, timeout=60) as resp:
                result = json.loads(resp.read().decode("utf-8"))
                items = result.get("data", [])
                items.sort(key=lambda x: x.get("index", 0))
                tokens = result.get("usage", {}).get("total_tokens", 0)
                vectors = [item["embedding"] for item in items]
                if len(vectors) == len(texts):
                    return vectors, tokens
                else:
                    raise ValueError(f"OpenAI retornó {len(vectors)} vectores para {len(texts)} textos")
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="ignore")
            last_error = f"HTTP {e.code}: {err_body}"
            if e.code == 429:
                sleep_time = min(30, attempt * 4)
                print(f"[Rate Limit 429] Reintento {attempt}/{max_retries}. Esperando {sleep_time}s...")
                time.sleep(sleep_time)
            elif e.code in (500, 502, 503, 504):
                sleep_time = attempt * 3
                print(f"[OpenAI Server Error {e.code}] Reintento {attempt}/{max_retries}. Esperando {sleep_time}s...")
                time.sleep(sleep_time)
            elif attempt == max_retries:
                raise Exception(last_error)
            else:
                time.sleep(2 * attempt)
        except Exception as e:
            last_error = str(e)
            if attempt == max_retries:
                raise Exception(f"Fallo de conexión tras {max_retries} intentos: {last_error}")
            sleep_time = attempt * 2.5
            time.sleep(sleep_time)

    raise Exception(f"No se pudo obtener embeddings tras {max_retries} intentos: {last_error}")


def process_batch(batch_rows: List[tuple], api_key: str, db_uri: str) -> Tuple[int, int]:
    """Procesa un lote: obtiene embeddings de OpenAI y actualiza la BD."""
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
    parser = argparse.ArgumentParser(
        description="Vectorización masiva de jurisprudencia del TCP con OpenAI (1536 dims)."
    )
    parser.add_argument(
        "--db-uri",
        type=str,
        default=DEFAULT_DB_URI,
        help=f"URI de PostgreSQL (defecto: {DEFAULT_DB_URI})"
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=100,
        help="Cantidad de chunks por llamada a OpenAI (defecto: 100)"
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=8,
        help="Hilos concurrentes para procesamiento (defecto: 8)"
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Límite opcional de chunks a vectorizar en esta sesión"
    )
    args = parser.parse_args()

    api_key = load_env_key()
    if not api_key:
        print("[!] Error: No se encontró OPENAI_API_KEY en .env ni en variables de entorno.")
        sys.exit(1)

    print("\n" + "=" * 75)
    print(f" VECTORIZACIÓN DE JURISPRUDENCIA TCP ({MODEL_NAME} - {TARGET_DIM} dims)")
    print("=" * 75)
    print(f" * Base de datos : {args.db_uri.split('@')[-1]}")
    print(f" * Concurrencia  : {args.concurrency} workers")
    print(f" * Batch Size    : {args.batch_size} chunks por llamada")
    print("-" * 75)

    # 1. Consultar chunks pendientes del TCP
    with psycopg.connect(args.db_uri) as conn:
        with conn.cursor() as cur:
            limit_sql = f"LIMIT {args.limit}" if args.limit else ""
            cur.execute(f"""
                SELECT id, texto
                FROM chunks
                WHERE embedding IS NULL AND origen_chunk = 'tcp_ficha'
                ORDER BY id ASC
                {limit_sql};
            """)
            pending_rows = cur.fetchall()

    total_pending = len(pending_rows)
    print(f" * Chunks TCP pendientes de vectorización: {total_pending:,}")

    if total_pending == 0:
        print("\n[✓] Todos los chunks del TCP ya cuentan con embedding vectorial.\n")
        return

    # 2. Dividir en lotes
    batches = [
        pending_rows[i:i + args.batch_size]
        for i in range(0, total_pending, args.batch_size)
    ]

    print(f" * Total lotes a enviar : {len(batches):,}")
    print("=" * 75 + "\n")

    t0 = time.time()
    total_processed = 0
    total_tokens_used = 0

    pbar = None
    if tqdm:
        pbar = tqdm(total=total_pending, desc="Vectorizando TCP", unit="chunks")

    with ThreadPoolExecutor(max_workers=args.concurrency) as executor:
        futures = {
            executor.submit(process_batch, b, api_key, args.db_uri): idx
            for idx, b in enumerate(batches)
        }

        for fut in as_completed(futures):
            if not keep_running:
                break
            try:
                processed_count, tokens_batch = fut.result()
                total_processed += processed_count
                total_tokens_used += tokens_batch
                if pbar:
                    pbar.update(processed_count)
            except Exception as e:
                print(f"\n[Error en lote] {e}")

    if pbar:
        pbar.close()

    elapsed = time.time() - t0
    cost_usd = (total_tokens_used / 1_000_000) * 0.02

    print("\n" + "=" * 75)
    print(" RESUMEN DE VECTORIZACIÓN TCP")
    print("=" * 75)
    print(f" Chunks procesados : {total_processed:,} / {total_pending:,}")
    print(f" Tokens consumidos : {total_tokens_used:,}")
    print(f" Costo estimado    : ~${cost_usd:.4f} USD")
    print(f" Tiempo total      : {elapsed:.2f} s ({elapsed/60:.2f} min)")
    print(f" Velocidad         : {total_processed/elapsed:.1f} chunks/s" if elapsed > 0 else "")
    print("=" * 75 + "\n")


if __name__ == "__main__":
    main()

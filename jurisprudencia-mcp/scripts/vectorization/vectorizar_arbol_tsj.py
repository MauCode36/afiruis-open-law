"""
Script para generar embeddings vectoriales de los nodos del Árbol Jurisprudencial TSJ
usando OpenAI text-embedding-3-small (o el modelo configurado en .env).
"""

import os
import sys
import logging
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import numpy as np
import psycopg
from pgvector.psycopg import register_vector
from src.config import DB_URI, get_embeddings

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

BATCH_SIZE = 250

def main():
    embeddings_model = get_embeddings()
    
    with psycopg.connect(DB_URI) as conn:
        register_vector(conn)
        with conn.cursor() as cur:
            cur.execute("""
                SELECT id, path_completo, nombre
                FROM tsj_arbol_nodos
                WHERE embedding IS NULL
                ORDER BY id ASC;
            """)
            nodos_pendientes = cur.fetchall()
            
    logger.info(f"Nodos pendientes por vectorizar: {len(nodos_pendientes)}")
    if not nodos_pendientes:
        logger.info("Todos los nodos ya están vectorizados.")
        return

    total = len(nodos_pendientes)
    for i in range(0, total, BATCH_SIZE):
        batch = nodos_pendientes[i:i + BATCH_SIZE]
        # Crear texto para embedding: "path_completo | Tema: nombre"
        textos = [f"{row[1]} | {row[2]}" for row in batch]
        ids = [row[0] for row in batch]
        
        try:
            vectors = embeddings_model.embed_documents(textos)
            records = [(np.array(v, dtype=np.float32), nid) for v, nid in zip(vectors, ids)]
            
            with psycopg.connect(DB_URI) as conn:
                register_vector(conn)
                with conn.cursor() as cur:
                    cur.executemany("""
                        UPDATE tsj_arbol_nodos
                        SET embedding = %s
                        WHERE id = %s;
                    """, records)
                    conn.commit()
                    
            logger.info(f"Vectorizados {min(i + BATCH_SIZE, total)}/{total} nodos...")
        except Exception as e:
            logger.error(f"Error al vectorizar lote {i}-{i+BATCH_SIZE}: {e}")
            break

    logger.info("¡Vectorización del Árbol Jurisprudencial completada!")

if __name__ == "__main__":
    main()

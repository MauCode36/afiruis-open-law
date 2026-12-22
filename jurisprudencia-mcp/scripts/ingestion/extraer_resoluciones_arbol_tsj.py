"""
Script asíncrono para descargar la relación de resoluciones vinculadas a cada nodo
del Árbol Jurisprudencial TSJ y almacenarlas en PostgreSQL (tsj_resolucion_arbol).
Mapea automáticamente con la tabla local de 'resoluciones'.
"""

import os
import sys
import asyncio
import logging
from typing import List, Dict, Any, Optional
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import httpx
import psycopg
from src.config import DB_URI

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

API_URL = "https://apigenesis.tsj.bo/api/v1/jurisprudencia/busqueda_arbol"
HEADERS = {
    "content-type": "application/json",
    "apikey": "CiAYFxnN4GwYgtDv+0jo8MSm1VuTZ53ah8aJ2L8GkgI=",
    "username": "buscadorgenesis",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko)"
}

CONCURRENCY_LIMIT = 6
PAGE_SIZE = 50

def parse_date(date_str: Optional[str]):
    """Convierte 'DD/MM/YYYY' a 'YYYY-MM-DD' para PostgreSQL."""
    if not date_str:
        return None
    try:
        parts = date_str.strip().split("/")
        if len(parts) == 3:
            return f"{parts[2]}-{parts[1]}-{parts[0]}"
    except Exception:
        pass
    return None

async def fetch_resoluciones_para_nodo(client: httpx.AsyncClient, semaphore: asyncio.Semaphore, nodo_id: int) -> List[Dict[str, Any]]:
    """Consulta la API de Genesis TSJ para obtener todas las resoluciones asignadas a un nodo."""
    all_resoluciones = []
    page = 1
    
    async with semaphore:
        while True:
            payload = {
                "paginate": {"page": page, "limit": PAGE_SIZE},
                "idTema": nodo_id
            }
            try:
                resp = await client.post(API_URL, headers=HEADERS, json=payload, timeout=30.0)
                if resp.status_code != 200:
                    logger.warning(f"Error {resp.status_code} al consultar nodo {nodo_id} en pag {page}")
                    break
                data = resp.json()
                if not data.get("success"):
                    break
                
                res_data = data.get("data", {})
                items = res_data.get("data", []) or []
                all_resoluciones.extend(items)
                
                meta = res_data.get("meta", {})
                total_pages = meta.get("totalPages", 1)
                if page >= total_pages or len(items) == 0:
                    break
                page += 1
            except Exception as e:
                logger.error(f"Excepción al consultar nodo {nodo_id}: {e}")
                break
                
    return all_resoluciones

async def procesar_lote_nodos(nodos_ids: List[int], batch_size: int = 100):
    """Descarga e inserta las resoluciones de un lote de nodos."""
    semaphore = asyncio.Semaphore(CONCURRENCY_LIMIT)
    
    # 1. Obtener mapeo local de id_origen -> resoluciones.id
    with psycopg.connect(DB_URI) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id_origen, id FROM resoluciones;")
            local_id_map = dict(cur.fetchall())
            
    logger.info(f"Cargados {len(local_id_map)} IDs de resoluciones locales en memoria.")

    async with httpx.AsyncClient(timeout=30.0) as client:
        for i in range(0, len(nodos_ids), batch_size):
            chunk = nodos_ids[i:i + batch_size]
            tasks = [fetch_resoluciones_para_nodo(client, semaphore, nid) for nid in chunk]
            resultados = await asyncio.gather(*tasks)
            
            # Preparar registros para inserción masiva
            registros_para_insertar = []
            total_items = 0
            for nid, res_list in zip(chunk, resultados):
                total_items += len(res_list)
                for r in res_list:
                    id_orig = r.get("id")
                    if not id_orig:
                        continue
                    local_res_id = local_id_map.get(id_orig)
                    registros_para_insertar.append((
                        nid,
                        id_orig,
                        r.get("nro_resolucion") or "",
                        parse_date(r.get("fecha_emision")),
                        r.get("sala"),
                        r.get("tipo_resolucion"),
                        r.get("magistrado"),
                        r.get("formas_resoluciones"),
                        local_res_id
                    ))
                    
            if registros_para_insertar:
                insert_sql = """
                    INSERT INTO tsj_resolucion_arbol (
                        nodo_id, id_resolucion_origen, nro_resolucion, fecha_emision,
                        sala, tipo_resolucion, magistrado, forma_resolucion, resolucion_id
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (nodo_id, id_resolucion_origen) DO UPDATE SET
                        resolucion_id = EXCLUDED.resolucion_id,
                        magistrado = EXCLUDED.magistrado,
                        forma_resolucion = EXCLUDED.forma_resolucion;
                """
                with psycopg.connect(DB_URI) as conn:
                    with conn.cursor() as cur:
                        cur.executemany(insert_sql, registros_para_insertar)
                        conn.commit()
                        
            logger.info(f"Procesados {min(i + batch_size, len(nodos_ids))}/{len(nodos_ids)} nodos. Total resoluciones encontradas en lote: {total_items}")

def main():
    # Obtener nodos
    with psycopg.connect(DB_URI) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT n.id 
                FROM tsj_arbol_nodos n
                LEFT JOIN tsj_resolucion_arbol ra ON n.id = ra.nodo_id
                WHERE ra.id IS NULL
                ORDER BY n.nivel DESC, n.id ASC;
            """)
            nodos_pendientes = [row[0] for row in cur.fetchall()]
            
    logger.info(f"Total de nodos pendientes por consultar: {len(nodos_pendientes)}")
    if not nodos_pendientes:
        logger.info("Todos los nodos ya han sido consultados.")
        return
        
    asyncio.run(procesar_lote_nodos(nodos_pendientes))
    
    # Resumen final
    with psycopg.connect(DB_URI) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT 
                    COUNT(DISTINCT nodo_id) AS nodos_con_resoluciones,
                    COUNT(*) AS total_vinculos,
                    COUNT(resolucion_id) AS vinculos_mapeados_local
                FROM tsj_resolucion_arbol;
            """)
            resumen = cur.fetchone()
            logger.info("=== RESUMEN DE VINCULACIÓN ARBOL <-> RESOLUCIONES ===")
            logger.info(f"• Nodos con resoluciones: {resumen[0]}")
            logger.info(f"• Total vínculos registrados: {resumen[1]}")
            logger.info(f"• Vínculos con resolución local existente: {resumen[2]}")

if __name__ == "__main__":
    main()

"""
Script para extraer, estructurar y cargar el catálogo completo del Árbol Jurisprudencial TSJ
en PostgreSQL (tsj_arbol_nodos).
"""

import os
import sys
import json
import logging
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import httpx
import psycopg
from src.config import DB_URI

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

API_URL = "https://apigenesis.tsj.bo/api/v1/catalogos/arbol_jurisprudencia"
HEADERS = {
    "apikey": "CiAYFxnN4GwYgtDv+0jo8MSm1VuTZ53ah8aJ2L8GkgI=",
    "username": "buscadorgenesis",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko)"
}

DATA_DIR = ROOT_DIR / "data"

def descargar_arbol_raw() -> dict:
    """Descarga el árbol jurisprudencial desde la API oficial de Genesis TSJ."""
    logger.info(f"Descargando catálogo de árbol jurisprudencial desde {API_URL}...")
    with httpx.Client(timeout=60.0) as client:
        response = client.get(API_URL, headers=HEADERS)
        response.raise_for_status()
        data = response.json()
        
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    raw_path = DATA_DIR / "arbol_jurisprudencia_raw.json"
    with open(raw_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    logger.info(f"Catálogo raw guardado en {raw_path}")
    return data

def aplanar_arbol(raw_data: dict) -> list[dict]:
    """
    Recorre recursivamente el árbol y genera una lista plana con metadatos jerárquicos:
    nivel, materia_raiz, path_completo, num_subnodos.
    """
    items_planos = []
    
    def recorrer_nodo(nodo: dict, materia_raiz: str, path_padre: str, nivel: int):
        nombre = nodo.get("nombre", "").strip()
        current_path = f"{path_padre} > {nombre}" if path_padre else nombre
        children = nodo.get("children", []) or []
        
        items_planos.append({
            "id": nodo["id"],
            "id_padre": nodo.get("id_padre"),
            "nombre": nombre,
            "materia_raiz": materia_raiz,
            "nivel": nivel,
            "path_completo": current_path,
            "num_subnodos": len(children)
        })
        
        for hijo in children:
            recorrer_nodo(hijo, materia_raiz=materia_raiz, path_padre=current_path, nivel=nivel + 1)

    for raiz in raw_data.get("data", []):
        nombre_raiz = raiz.get("nombre", "").strip()
        recorrer_nodo(raiz, materia_raiz=nombre_raiz, path_padre="", nivel=1)

    logger.info(f"Total de nodos aplanados: {len(items_planos)}")
    return items_planos

def cargar_nodos_en_postgres(nodos: list[dict]):
    """Carga los nodos estructurados en la tabla tsj_arbol_nodos."""
    logger.info(f"Insertando {len(nodos)} nodos en PostgreSQL (tsj_arbol_nodos)...")
    
    # Ordenar por nivel ascendente para respetar foreign key de id_padre
    nodos_ordenados = sorted(nodos, key=lambda x: x["nivel"])
    
    insert_sql = """
        INSERT INTO tsj_arbol_nodos (id, id_padre, nombre, materia_raiz, nivel, path_completo, num_subnodos)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (id) DO UPDATE SET
            id_padre = EXCLUDED.id_padre,
            nombre = EXCLUDED.nombre,
            materia_raiz = EXCLUDED.materia_raiz,
            nivel = EXCLUDED.nivel,
            path_completo = EXCLUDED.path_completo,
            num_subnodos = EXCLUDED.num_subnodos;
    """
    
    with psycopg.connect(DB_URI) as conn:
        with conn.cursor() as cur:
            batch = [
                (
                    n["id"],
                    n["id_padre"],
                    n["nombre"],
                    n["materia_raiz"],
                    n["nivel"],
                    n["path_completo"],
                    n["num_subnodos"]
                )
                for n in nodos_ordenados
            ]
            cur.executemany(insert_sql, batch)
            conn.commit()
            
            # Estadísticas
            cur.execute("""
                SELECT materia_raiz, COUNT(*), MAX(nivel)
                FROM tsj_arbol_nodos
                GROUP BY materia_raiz
                ORDER BY COUNT(*) DESC;
            """)
            stats = cur.fetchall()
            
    logger.info("=== ESTADÍSTICAS DEL ÁRBOL JURISPRUDENCIAL EN POSTGRESQL ===")
    for mat, count, max_niv in stats:
        logger.info(f"• {mat:<50} | Nodos: {count:>5} | Profundidad Máx: {max_niv}")

def main():
    raw_data = descargar_arbol_raw()
    nodos = aplanar_arbol(raw_data)
    cargar_nodos_en_postgres(nodos)
    logger.info("¡Extracción y carga del árbol completada exitosamente!")

if __name__ == "__main__":
    main()

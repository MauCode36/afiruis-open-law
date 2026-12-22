"""
Herramientas para interactuar con la Taxonomía y Árbol Jurisprudencial del TSJ.
Permite búsqueda ontológica híbrida (Vectorial + BM25) sobre los 10.273 nodos oficiales.
"""

from typing import Any, Dict, List, Optional

import numpy as np
import psycopg
from langchain_core.tools import tool
from pgvector.psycopg import register_vector

from src.config import DB_URI, get_embeddings


def _build_materia_filter(materia: Optional[str]):
    if not materia:
        return "", []
    m = materia.strip().lower()
    if any(k in m for k in ["social", "laboral", "trabajo"]):
        return "AND (materia_raiz ILIKE '%%Social%%' OR materia_raiz ILIKE '%%Trabajo%%')", []
    elif "civil" in m:
        return "AND (materia_raiz ILIKE '%%Civil%%' OR materia_raiz ILIKE '%%Comercial%%' OR materia_raiz ILIKE '%%Familia%%')", []
    elif "penal" in m:
        return "AND (materia_raiz ILIKE '%%Penal%%')", []
    elif any(k in m for k in ["tributario", "aduanero"]):
        return "AND (materia_raiz ILIKE '%%Tributario%%' OR materia_raiz ILIKE '%%Aduanero%%')", []
    elif "constitucional" in m:
        return "AND (materia_raiz ILIKE '%%Constitucional%%')", []
    elif "administrativo" in m:
        return "AND (materia_raiz ILIKE '%%Administrativo%%')", []
    else:
        return "AND (materia_raiz ILIKE %s)", [f"%{materia}%"]

@tool
def buscar_temas_arbol(
    query: str,
    materia: Optional[str] = None,
    limit: int = 5
) -> List[Dict[str, Any]]:
    """
    Busca dentro de los 10.273 nodos del Árbol Jurisprudencial oficial del TSJ de Bolivia.
    Identifica la figura jurídica, instituto dogmático o línea doctrinal exacta clasificada por el TSJ.
    
    Args:
        query: Término jurídico, figura legal o hechos del caso (ej: 'Usucapión decenal posesión pacífica', 'Dolo en asesinato').
        materia: Filtro opcional por rama (ej: 'Civil', 'Penal', 'Trabajo', 'Tributario', 'Administrativo').
        limit: Cantidad de ramas o temas a retornar (default: 5).
        
    Returns:
        Lista de nodos temáticos con su path jerárquico completo, materia raíz, nivel y número de resoluciones asociadas.
    """
    embeddings_model = get_embeddings()
    query_vector = np.array(embeddings_model.embed_query(query), dtype=np.float32)

    materia_sql, materia_params = _build_materia_filter(materia)

    with psycopg.connect(DB_URI) as conn:
        register_vector(conn)
        with conn.cursor() as cur:
            # 1. Búsqueda Vectorial de Nodos
            cur.execute(f"""
                SELECT id, id_padre, nombre, materia_raiz, nivel, path_completo, num_subnodos,
                       1 - (embedding <=> %s) AS score_vec
                FROM tsj_arbol_nodos
                WHERE embedding IS NOT NULL {materia_sql}
                ORDER BY embedding <=> %s
                LIMIT 20;
            """, [query_vector] + materia_params + [query_vector])
            vec_rows = cur.fetchall()

            # 2. Búsqueda Léxica BM25 de Nodos
            cur.execute(f"""
                SELECT id, id_padre, nombre, materia_raiz, nivel, path_completo, num_subnodos,
                       ts_rank_cd(tsv, plainto_tsquery('spanish', %s)) AS score_bm25
                FROM tsj_arbol_nodos
                WHERE tsv @@ plainto_tsquery('spanish', %s) {materia_sql}
                ORDER BY score_bm25 DESC
                LIMIT 20;
            """, [query, query] + materia_params)
            bm25_rows = cur.fetchall()

            # Fusionar con Reciprocal Rank Fusion (RRF, k=60)
            rrf_scores = {}
            node_data = {}

            for rank, row in enumerate(vec_rows):
                nid = row[0]
                node_data[nid] = row
                rrf_scores[nid] = rrf_scores.get(nid, 0.0) + (1.0 / (60 + rank + 1))

            for rank, row in enumerate(bm25_rows):
                nid = row[0]
                node_data[nid] = row
                rrf_scores[nid] = rrf_scores.get(nid, 0.0) + (1.0 / (60 + rank + 1))

            sorted_nodes = sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True)[:limit]

            results = []
            for nid, score in sorted_nodes:
                row = node_data[nid]
                # Contar resoluciones vinculadas si la tabla existe
                cur.execute("SELECT COUNT(*) FROM tsj_resolucion_arbol WHERE nodo_id = %s;", [nid])
                cnt_res = cur.fetchone()[0]

                results.append({
                    "nodo_id": row[0],
                    "nombre_tema": row[2],
                    "materia_raiz": row[3],
                    "nivel_jerarquia": row[4],
                    "path_completo": row[5],
                    "num_subnodos": row[6],
                    "total_resoluciones_tsj": cnt_res,
                    "score_rrf": round(score, 4)
                })

    return results

@tool
def obtener_jurisprudencia_por_nodo(
    nodo_id: int,
    limit: int = 5
) -> List[Dict[str, Any]]:
    """
    Obtiene las resoluciones y Autos Supremos rectoras asignadas específicamente a un nodo temático del TSJ.
    
    Args:
        nodo_id: ID del nodo temático del árbol jurisprudencial.
        limit: Cantidad de resoluciones a retornar (default: 5).
        
    Returns:
        Lista de Autos Supremos o Sentencias vinculadas con número de resolución, sala, magistrado, forma de resolución y fecha.
    """
    with psycopg.connect(DB_URI) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT ra.id_resolucion_origen, ra.nro_resolucion, ra.fecha_emision, ra.sala,
                       ra.tipo_resolucion, ra.magistrado, ra.forma_resolucion, ra.resolucion_id,
                       n.path_completo
                FROM tsj_resolucion_arbol ra
                JOIN tsj_arbol_nodos n ON ra.nodo_id = n.id
                WHERE ra.nodo_id = %s
                ORDER BY ra.fecha_emision DESC NULLS LAST
                LIMIT %s;
            """, [nodo_id, limit])
            rows = cur.fetchall()

            results = []
            for r in rows:
                results.append({
                    "id_origen": r[0],
                    "nro_resolucion": r[1],
                    "fecha_emision": str(r[2]) if r[2] else None,
                    "sala": r[3],
                    "tipo_resolucion": r[4],
                    "magistrado": r[5],
                    "forma_resolucion": r[6],
                    "esta_en_bd_local": bool(r[7]),
                    "path_tema": r[8]
                })

    return results

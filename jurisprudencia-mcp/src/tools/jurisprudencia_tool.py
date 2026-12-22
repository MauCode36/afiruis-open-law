"""
Herramientas de recuperación sobre la base de datos de Jurisprudencia en PostgreSQL.
Implementa Búsqueda Híbrida (BM25 + Similitud Coseno Vectorial + RRF),
inspección de resolución completa y filtros por taxonomía.
"""

from typing import Any, Dict, List, Optional

import numpy as np
import psycopg
from langchain_core.tools import tool
from pgvector.psycopg import register_vector

from src.config import DB_URI, get_embeddings


def _build_materia_clause(materia: Optional[str]):
    """Construye una cláusula WHERE robusta que cubre materias, salas y sinónimos procesales en Bolivia."""
    if not materia:
        return "", []
    m_clean = materia.strip().lower()
    if any(k in m_clean for k in ["social", "laboral", "trabajo"]):
        return "AND (r.materia ILIKE '%%Social%%' OR r.materia ILIKE '%%Trabajo%%' OR r.sala ILIKE '%%Social%%')", []
    elif "civil" in m_clean:
        return "AND (r.materia ILIKE '%%Civil%%' OR r.sala ILIKE '%%Civil%%' OR r.materia ILIKE '%%Comercial%%' OR r.materia ILIKE '%%Familia%%')", []
    elif "penal" in m_clean:
        return "AND (r.materia ILIKE '%%Penal%%' OR r.sala ILIKE '%%Penal%%')", []
    elif any(k in m_clean for k in ["plena", "constitucional", "tcp"]):
        return "AND (r.sala ILIKE '%%Plena%%' OR r.materia ILIKE '%%Constitucional%%' OR r.fuente = 'tcp')", []
    else:
        return "AND (r.materia ILIKE %s OR r.sala ILIKE %s)", [f"%{materia}%", f"%{materia}%"]

@tool
def buscar_jurisprudencia_hibrida(
    query: str,
    materia: Optional[str] = None,
    tipo_jurisprudencia: Optional[str] = None,
    limit: int = 5
) -> List[Dict[str, Any]]:
    """
    Busca jurisprudencia relevante utilizando búsqueda híbrida (Semántica Vectorial + Palabras Clave BM25)
    fusionadas con Reciprocal Rank Fusion (RRF).
    
    Args:
        query: Consulta jurídica o descripción del caso con palabras del usuario.
        materia: Filtro opcional por materia (ej. 'Civil', 'Penal', 'Social', 'Constitucional', 'Sala Plena').
        tipo_jurisprudencia: Filtro opcional por tipo dogmático (ej. 'Fundadora', 'Reiteradora', 'Moduladora', 'Integradora').
        limit: Cantidad máxima de resultados a retornar (default: 5).
        
    Returns:
        Lista de fichas jurisprudenciales más relevantes con número de resolución, sala, 
        ratio decidendi, restrictor, tipo_jurisprudencia, máxima y fragmento de texto.
    """
    embeddings_model = get_embeddings()
    query_vector = np.array(embeddings_model.embed_query(query), dtype=np.float32)

    materia_filter_sql, materia_params = _build_materia_clause(materia)
    tipo_filter_sql = "AND f.tipo_jurisprudencia ILIKE %s" if tipo_jurisprudencia else ""
    tipo_params = [f"%{tipo_jurisprudencia.strip()}%"] if tipo_jurisprudencia else []

    with psycopg.connect(DB_URI) as conn:
        register_vector(conn)
        with conn.cursor() as cur:
            # 1. Búsqueda Vectorial (Top 25 por similitud coseno)
            params_vec = [query_vector] + materia_params + tipo_params + [query_vector]

            cur.execute(f"""
                SELECT c.id, c.resolucion_id, c.ficha_id, r.id_origen, r.nro_resolucion, r.sala, r.materia,
                       r.fecha_emision, f.restrictor, f.tipo_jurisprudencia, f.descriptor, f.maxima, f.ratio_decidendi,
                       r.fuente, 1 - (c.embedding <=> %s) AS score_vector,
                       c.texto, c.origen_chunk
                FROM chunks c
                JOIN resoluciones r ON c.resolucion_id = r.id
                LEFT JOIN LATERAL (
                    SELECT f2.restrictor, f2.tipo_jurisprudencia, f2.descriptor, f2.maxima, f2.ratio_decidendi
                    FROM fichas_jurisprudenciales f2
                    WHERE (c.ficha_id IS NOT NULL AND f2.id = c.ficha_id)
                       OR (c.ficha_id IS NULL AND f2.resolucion_id = r.id)
                    ORDER BY (CASE WHEN c.ficha_id IS NOT NULL AND f2.id = c.ficha_id THEN 0 ELSE 1 END), f2.numero_ficha ASC
                    LIMIT 1
                ) f ON TRUE
                WHERE c.embedding IS NOT NULL {materia_filter_sql} {tipo_filter_sql}
                ORDER BY c.embedding <=> %s
                LIMIT 25;
            """, params_vec)

            vec_results = cur.fetchall()

            # 2. Búsqueda Léxica BM25 (Top 25 por ts_rank)
            params_bm25 = [query] + materia_params + tipo_params + [query]
            cur.execute(f"""
                SELECT c.id, c.resolucion_id, c.ficha_id, r.id_origen, r.nro_resolucion, r.sala, r.materia,
                       r.fecha_emision, f.restrictor, f.tipo_jurisprudencia, f.descriptor, f.maxima, f.ratio_decidendi,
                       r.fuente, ts_rank_cd(c.tsv, plainto_tsquery('spanish', %s)) AS score_bm25,
                       c.texto, c.origen_chunk
                FROM chunks c
                JOIN resoluciones r ON c.resolucion_id = r.id
                LEFT JOIN LATERAL (
                    SELECT f2.restrictor, f2.tipo_jurisprudencia, f2.descriptor, f2.maxima, f2.ratio_decidendi
                    FROM fichas_jurisprudenciales f2
                    WHERE (c.ficha_id IS NOT NULL AND f2.id = c.ficha_id)
                       OR (c.ficha_id IS NULL AND f2.resolucion_id = r.id)
                    ORDER BY (CASE WHEN c.ficha_id IS NOT NULL AND f2.id = c.ficha_id THEN 0 ELSE 1 END), f2.numero_ficha ASC
                    LIMIT 1
                ) f ON TRUE
                WHERE c.tsv @@ plainto_tsquery('spanish', %s) {materia_filter_sql} {tipo_filter_sql}
                ORDER BY score_bm25 DESC
                LIMIT 25;
            """, params_bm25)

            bm25_results = cur.fetchall()

    # 3. Fusión RRF (Reciprocal Rank Fusion con k=60 y bonificación a fichas doctrinales)
    rrf_scores = {}
    doc_data = {}
    k = 60.0

    # Agregar ranking vectorial con boost a fichas doctrinales
    for rank, row in enumerate(vec_results, start=1):
        chunk_id = row[0]
        origen = row[16] if len(row) > 16 else ""
        bonus = 1.30 if origen in ("ficha", "tcp_ficha") else 1.0
        rrf_scores[chunk_id] = rrf_scores.get(chunk_id, 0.0) + ((1.0 / (k + rank)) * bonus)
        if chunk_id not in doc_data:
            doc_data[chunk_id] = row

    # Agregar ranking BM25 con boost a fichas doctrinales
    for rank, row in enumerate(bm25_results, start=1):
        chunk_id = row[0]
        origen = row[16] if len(row) > 16 else ""
        bonus = 1.30 if origen in ("ficha", "tcp_ficha") else 1.0
        rrf_scores[chunk_id] = rrf_scores.get(chunk_id, 0.0) + ((1.0 / (k + rank)) * bonus)
        if chunk_id not in doc_data:
            doc_data[chunk_id] = row

    # Ordenar por score RRF descendente
    sorted_chunk_ids = sorted(rrf_scores.keys(), key=lambda cid: rrf_scores[cid], reverse=True)[:limit]

    formatted_results = []
    for cid in sorted_chunk_ids:
        row = doc_data[cid]
        c_id, res_id, f_id, id_origen, nro_res, sala, mat, f_emision, rest, tipo_j, desc, maxima, ratio_dec_raw, fuente, score, texto, origen_chunk = row

        if fuente == 'tcp':
            link = f"https://jurisprudencia.tcpbolivia.bo/Fichas/FichaResultado/{id_origen}"
        elif nro_res:
            link = f"/api/v1/jurisprudencia/render?id={nro_res}"
        else:
            link = f"/api/v1/jurisprudencia/render?id={id_origen}" if id_origen else "https://jurisprudencia.tsj.bo"

        formatted_results.append({
            "chunk_id": c_id,
            "resolucion_id": res_id,
            "id_origen": id_origen,
            "fuente": fuente or "tsj",
            "nro_resolucion": nro_res,
            "sala": sala or mat or ("TCP" if fuente == 'tcp' else "TSJ"),
            "materia": mat or ("Constitucional" if fuente == 'tcp' else "Ordinaria"),
            "fecha_emision": str(f_emision) if f_emision else None,
            "restrictor": rest,
            "tipo_jurisprudencia": tipo_j,
            "descriptor": desc,
            "maxima": maxima,
            "ratio_decidendi_raw": ratio_dec_raw,
            "score": float(score) if score is not None else 0.0,
            "rrf_score": round(rrf_scores[cid], 5),
            "texto": texto,
            "link_oficial": link,
            "origen_chunk": origen_chunk
        })

    return formatted_results

@tool
def obtener_resolucion_completa(nro_resolucion: str) -> Dict[str, Any]:
    """
    Obtiene los detalles completos de una resolución judicial por su número de Auto Supremo
    (ej. 'AS/0097/2020', 'AS/0528/2021'). Útil cuando el resumen de la ficha es insuficiente.
    
    Args:
        nro_resolucion: Número exacto de la resolución (ej. 'AS/0097/2020').
        
    Returns:
        Diccionario con todos los metadatos de la resolución, demandante, demandado, proceso,
        y texto de las fichas doctrinales asociadas.
    """
    with psycopg.connect(DB_URI) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT id, id_origen, nro_resolucion, fecha_emision, sala, materia, departamento,
                       forma_resolucion, magistrado, nro_expediente, demandante, demandado, proceso, fuente
                FROM resoluciones
                WHERE nro_resolucion ILIKE %s
                LIMIT 1;
            """, (f"%{nro_resolucion.strip()}%",))

            row = cur.fetchone()
            if not row:
                return {"error": f"No se encontró la resolución con número {nro_resolucion}"}

            res_id = row[0]
            id_origen = row[1]
            fuente = row[13] or "tsj"

            # Obtener fichas asociadas
            cur.execute("""
                SELECT numero_ficha, descriptor, restrictor, tipo_jurisprudencia,
                       ratio_decidendi, maxima, sintesis, precedente, metadata
                FROM fichas_jurisprudenciales
                WHERE resolucion_id = %s
                ORDER BY numero_ficha;
            """, (res_id,))

            fichas_rows = cur.fetchall()
            fichas = []
            for f in fichas_rows:
                fichas.append({
                    "numero_ficha": f[0],
                    "descriptor": f[1],
                    "restrictor": f[2],
                    "tipo_jurisprudencia": f[3],
                    "ratio_decidendi": f[4],
                    "maxima": f[5],
                    "sintesis": f[6],
                    "precedente": f[7],
                    "metadata": f[8] if len(f) > 8 else {}
                })

            primera_ficha = fichas[0] if fichas else {}

            if fuente == 'tcp':
                link_oficial = f"https://jurisprudencia.tcpbolivia.bo/Fichas/FichaResultado/{id_origen}"
            elif row[2]:
                link_oficial = f"/api/v1/jurisprudencia/render?id={row[2]}"
            else:
                link_oficial = f"/api/v1/jurisprudencia/render?id={id_origen}" if id_origen else "https://jurisprudencia.tsj.bo"

            return {
                "id": row[0],
                "id_origen": id_origen,
                "fuente": fuente,
                "nro_resolucion": row[2],
                "fecha_emision": str(row[3]) if row[3] else None,
                "sala": row[4],
                "materia": row[5],
                "departamento": row[6],
                "forma_resolucion": row[7],
                "magistrado": row[8],
                "nro_expediente": row[9],
                "demandante": row[10],
                "demandado": row[11],
                "proceso": row[12],
                "tipo_jurisprudencia": primera_ficha.get("tipo_jurisprudencia"),
                "restrictor": primera_ficha.get("restrictor"),
                "maxima": primera_ficha.get("maxima"),
                "fichas": fichas,
                "link_oficial": link_oficial
            }

def check_db_connection() -> bool:
    """Verifica si la base de datos PostgreSQL está accesible."""
    try:
        with psycopg.connect(DB_URI, connect_timeout=3) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1;")
                return bool(cur.fetchone())
    except Exception:
        return False


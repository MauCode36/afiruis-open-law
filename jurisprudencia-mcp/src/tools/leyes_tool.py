"""
Herramientas de búsqueda y extracción de legislación boliviana.
Soporta búsqueda híbrida local sobre PostgreSQL (HNSW + BM25 RRF) de los Códigos Madre de Bolivia
y búsqueda web en tiempo real sobre Lexivox / Gaceta Oficial como fallback.
"""

import warnings

warnings.filterwarnings("ignore")

import re
from typing import Any, Dict, List, Optional

import httpx
import psycopg
from bs4 import BeautifulSoup
from ddgs import DDGS
from langchain_core.tools import tool
from pgvector.psycopg import register_vector

from src.config import DB_URI, get_embeddings


@tool
def buscar_legislacion_local_hibrida(
    query: str,
    codigo_norma: Optional[str] = None,
    materia: Optional[str] = None,
    limit: int = 4
) -> List[Dict[str, Any]]:
    """
    Busca artículos específicos en los Códigos y Leyes Fundamentales de Bolivia (CPE, Código Civil, 
    Código Procesal Civil Ley 439, Código Penal, Ley 1970 CPP con reformas Ley 1173, Ley General del Trabajo,
    Código de las Familias Ley 603, Código Niña Niño Ley 548, Código de Comercio, Código Tributario, etc.)
    mediante Búsqueda Híbrida Vectorial (HNSW) y Léxica (BM25) en PostgreSQL.
    
    Args:
        query: Término de búsqueda jurídica, figura legal o artículo (ej. 'usucapion decenal requisitos', 'anticresis validez registro', 'cesacion detencion preventiva').
        codigo_norma: Filtro opcional por código o ley (ej. 'Código Civil', 'Ley 439', 'LGT', 'CPE', 'Ley 1970').
        materia: Filtro opcional por materia procesal/sustantiva (ej. 'Penal', 'Civil', 'Laboral', 'Familia', 'Comercial', 'Tributario'). Siempre incluye normas Constitucionales (CPE).
        limit: Cantidad de artículos más relevantes a retornar (default: 4).
        
    Returns:
        Lista de artículos ordenados por relevancia RRF con su número, epígrafe, jerarquía y texto íntegro.
    """
    results = []

    try:
        embeddings_model = get_embeddings()
        query_vector = embeddings_model.embed_query(query)
    except Exception:
        query_vector = None

    try:
        conn = psycopg.connect(DB_URI)
        register_vector(conn)

        with conn.cursor() as cur:
            # Cláusula de filtro opcional por norma y materia
            filter_clauses = ""
            params_vec = []
            params_bm25 = []

            if codigo_norma:
                filter_clauses += " AND (a.codigo_norma ILIKE %s OR n.titulo ILIKE %s)"
                params_vec.extend([f"%{codigo_norma}%", f"%{codigo_norma}%"])
                params_bm25.extend([f"%{codigo_norma}%", f"%{codigo_norma}%"])

            if materia and str(materia).strip():
                m_clean = str(materia).strip()
                filter_clauses += " AND (n.materia ILIKE %s OR n.materia = 'Constitucional')"
                params_vec.append(f"%{m_clean}%")
                params_bm25.append(f"%{m_clean}%")

            # 1. Búsqueda Vectorial HNSW
            vec_results = {}
            if query_vector is not None:
                q_vec_sql = f"""
                    SELECT 
                        a.id, a.codigo_norma, a.numero_articulo, a.titulo_articulo,
                        a.jerarquia_texto, a.contenido_texto, n.url_oficial, n.titulo as titulo_norma,
                        a.estado_vigencia, a.modificado_por, a.nota_vigencia,
                        (a.embedding <=> %s::vector) as distance
                    FROM normas_articulos a
                    JOIN normas n ON a.norma_id = n.id
                    WHERE 1=1 {filter_clauses}
                    ORDER BY distance ASC
                    LIMIT {limit * 3};
                """
                cur.execute(q_vec_sql, [query_vector] + params_vec)
                for rank, row in enumerate(cur.fetchall()):
                    vec_results[row[0]] = {
                        "rank": rank + 1,
                        "data": row
                    }

            # 2. Búsqueda Léxica BM25 (tsvector spanish)
            bm25_results = {}
            q_bm25_sql = f"""
                SELECT 
                    a.id, a.codigo_norma, a.numero_articulo, a.titulo_articulo,
                    a.jerarquia_texto, a.contenido_texto, n.url_oficial, n.titulo as titulo_norma,
                    a.estado_vigencia, a.modificado_por, a.nota_vigencia,
                    ts_rank_cd(a.tsv, websearch_to_tsquery('spanish', %s)) as score
                FROM normas_articulos a
                JOIN normas n ON a.norma_id = n.id
                WHERE a.tsv @@ websearch_to_tsquery('spanish', %s) {filter_clauses}
                ORDER BY score DESC
                LIMIT {limit * 3};
            """
            cur.execute(q_bm25_sql, [query, query] + params_bm25)
            for rank, row in enumerate(cur.fetchall()):
                bm25_results[row[0]] = {
                    "rank": rank + 1,
                    "data": row
                }

            # 3. Fusión RRF (Reciprocal Rank Fusion, k=60)
            all_ids = set(vec_results.keys()).union(set(bm25_results.keys()))
            rrf_scores = {}
            row_data_map = {}

            k = 60
            for art_id in all_ids:
                score = 0.0
                if art_id in vec_results:
                    score += 1.0 / (k + vec_results[art_id]["rank"])
                    row_data_map[art_id] = vec_results[art_id]["data"]
                if art_id in bm25_results:
                    score += 1.0 / (k + bm25_results[art_id]["rank"])
                    row_data_map[art_id] = bm25_results[art_id]["data"]
                rrf_scores[art_id] = score

            # Ordenar por score RRF descendente
            sorted_arts = sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True)[:limit]

            for art_id, score in sorted_arts:
                r = row_data_map[art_id]
                cod = r[1]
                num = r[2]
                epigrafe = r[3] or ""
                jerarquia = r[4] or ""
                contenido = r[5]
                url = r[6] or "https://www.lexivox.org"
                estado_vigencia = r[8] or "VIGENTE"
                modificado_por = r[9] or ""
                nota_vigencia = r[10] or ""

                tag = ""
                if estado_vigencia == "INCONSTITUCIONAL":
                    tag = " [EXPULSADO - INCONSTITUCIONAL]"
                elif estado_vigencia in ["DEROGADO_EXPRESO", "DEROGADO_TACITO"]:
                    tag = " [DEROGADO]"
                elif estado_vigencia == "MODIFICADO" and modificado_por:
                    tag = f" [MODIFICADO - {modificado_por}]"

                titulo_formateado = f"{cod} Art. {num}" + (f" ({epigrafe})" if epigrafe else "") + tag

                extracto_final = contenido
                if nota_vigencia:
                    extracto_final = f"[NOTA DE VIGENCIA]: {nota_vigencia}\n\n{contenido}"

                results.append({
                    "titulo": titulo_formateado,
                    "norma": cod,
                    "numero_articulo": num,
                    "epigrafe": epigrafe,
                    "jerarquia": jerarquia,
                    "estado_vigencia": estado_vigencia,
                    "modificado_por": modificado_por,
                    "nota_vigencia": nota_vigencia,
                    "extracto": extracto_final,
                    "url": url,
                    "score_rrf": round(score, 4),
                    "fuente": "Legislación Local Oficial (PostgreSQL)"
                })

        conn.close()
    except Exception as e:
        print(f"⚠️ Error en buscar_legislacion_local_hibrida: {e}")

    return results

@tool
def obtener_articulo_exacto(codigo_norma: str, numero_articulo: str) -> Dict[str, Any]:
    """
    Obtiene el texto íntegro e inalterado de un artículo exacto en la legislación boliviana (ej. Código Civil Art 138).
    
    Args:
        codigo_norma: Nombre o código de la norma (ej. 'Código Civil', 'Ley 439', 'CPE', 'Ley 1970', 'LGT', 'DS 3770').
        numero_articulo: Número del artículo a consultar (ej. '138', '1429', '621', '1').
        
    Returns:
        Diccionario con el texto completo del artículo, su jerarquía, estado de vigencia y enlace oficial.
    """
    try:
        conn = psycopg.connect(DB_URI)
        with conn.cursor() as cur:
            cur.execute("""
                SELECT 
                    a.codigo_norma, a.numero_articulo, a.titulo_articulo,
                    a.jerarquia_texto, a.contenido_texto, n.url_oficial, n.titulo,
                    a.estado_vigencia, a.modificado_por, a.nota_vigencia
                FROM normas_articulos a
                JOIN normas n ON a.norma_id = n.id
                WHERE (a.codigo_norma ILIKE %s OR n.titulo ILIKE %s)
                  AND a.numero_articulo = %s
                LIMIT 1;
            """, (f"%{codigo_norma}%", f"%{codigo_norma}%", str(numero_articulo).strip()))

            row = cur.fetchone()
            conn.close()

            if row:
                return {
                    "codigo_norma": row[0],
                    "numero_articulo": row[1],
                    "titulo_articulo": row[2] or "",
                    "jerarquia_texto": row[3] or "",
                    "contenido_texto": row[4],
                    "url_oficial": row[5],
                    "titulo_norma": row[6],
                    "estado_vigencia": row[7] or "VIGENTE",
                    "modificado_por": row[8] or "",
                    "nota_vigencia": row[9] or ""
                }
            else:
                return {"error": f"No se encontró el Artículo {numero_articulo} para la norma '{codigo_norma}'"}
    except Exception as e:
        return {"error": f"Error de consulta en PostgreSQL: {str(e)}"}

@tool
def buscar_legislacion_lexivox(query: str, top_k: int = 4) -> List[Dict[str, Any]]:
    """
    Busca artículos, leyes, códigos y decretos supremos de Bolivia en el portal jurídico Lexivox.org 
    y en la Gaceta Oficial del Estado Plurinacional de Bolivia vía web. Usar solo si la norma no existe en la base local.
    
    Args:
        query: Término de búsqueda jurídica o artículo de ley.
        top_k: Número máximo de resultados a retornar (default: 4).
        
    Returns:
        Lista de artículos o normas encontradas con título, extracto relevante, número de norma y URL oficial.
    """
    search_query = f"site:lexivox.org {query}"
    results = []

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with DDGS() as ddgs:
                raw_results = list(ddgs.text(search_query, max_results=top_k))

        for r in raw_results:
            title = r.get("title", "")
            snippet = r.get("body", "")
            url = r.get("href", "")

            norma_match = re.search(r'(Ley\s*N[°o]?\s*\d+|Decreto\s*Supremo\s*N[°o]?\s*\d+|C[oó]digo\s+[A-Za-z]+)', title, re.IGNORECASE)
            norma_nombre = norma_match.group(0) if norma_match else "Norma Boliviana"

            results.append({
                "titulo": title,
                "norma": norma_nombre,
                "extracto": snippet,
                "url": url,
                "fuente": "Lexivox (Web Fallback)"
            })
    except Exception:
        return []

    return results

@tool
def extraer_contenido_norma_lexivox(url: str) -> Dict[str, Any]:
    """
    Extrae el contenido textual limpio de una norma o artículo específico desde una URL de Lexivox vía web.
    
    Args:
        url: URL válida de Lexivox (ej. 'https://www.lexivox.org/norms/BO-L-N439.html').
        
    Returns:
        Diccionario con el título de la norma, fecha de promulgación y texto de los artículos.
    """
    if not url or "lexivox.org" not in url:
        return {"error": "URL no válida para Lexivox"}

    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        with httpx.Client(timeout=10.0, follow_redirects=True, headers=headers) as client:
            resp = client.get(url)
            if resp.status_code != 200:
                return {"error": f"HTTP {resp.status_code} al consultar la norma en Lexivox"}

            soup = BeautifulSoup(resp.text, "html.parser")

            title = soup.find("h1")
            title_text = title.get_text(strip=True) if title else "Norma Lexivox"

            content_div = soup.find("div", class_="norma-cuerpo") or soup.find("div", id="content") or soup.find("body")
            if not content_div:
                return {"error": "No se pudo localizar el cuerpo de la norma en el documento"}

            for tag in content_div(["script", "style", "nav", "footer"]):
                tag.decompose()

            text = content_div.get_text(separator="\n", strip=True)
            preview = text[:3000] + ("\n... [Contenido truncado]" if len(text) > 3000 else "")

            return {
                "titulo": title_text,
                "url": url,
                "texto_normativo": preview
            }
    except Exception as e:
        return {"error": f"Error al extraer norma: {str(e)}", "url": url}

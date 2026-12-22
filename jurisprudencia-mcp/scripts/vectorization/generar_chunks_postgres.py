#!/usr/bin/env python3
"""
Script de segmentación semántica (Chunking) para resoluciones judiciales.
Lee los archivos Markdown y las fichas de PostgreSQL, segmenta por encabezados y almacena
cada fragmento en la tabla 'chunks' con 'embedding = NULL'.
"""

import json
import os
import re
import sys
import time
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional
from concurrent.futures import ThreadPoolExecutor
import psycopg

DB_URI = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5434/jurisprudencia_db")

HEADER_PATTERN = re.compile(r'^(#{1,3})\s+(.+)$', re.M)

def recursive_split_text(text: str, max_chunk_size: int = 1500, overlap: int = 200) -> List[str]:
    """Divide un texto largo respetando párrafos y oraciones."""
    if len(text) <= max_chunk_size:
        return [text]
        
    paragraphs = text.split("\n\n")
    chunks = []
    current_chunk = []
    current_length = 0
    
    for p in paragraphs:
        p_clean = p.strip()
        if not p_clean:
            continue
            
        # Si un solo párrafo excede max_chunk_size, dividir por oraciones o líneas
        if len(p_clean) > max_chunk_size:
            # Vaciar el chunk actual primero
            if current_chunk:
                chunks.append("\n\n".join(current_chunk))
                current_chunk = []
                current_length = 0
                
            sentences = re.split(r'(?<=[.!?])\s+', p_clean)
            sub_chunk = []
            sub_len = 0
            for s in sentences:
                if sub_len + len(s) + 1 > max_chunk_size and sub_chunk:
                    chunks.append(" ".join(sub_chunk))
                    # Overlap de la última oración si cabe
                    last_s = sub_chunk[-1] if len(sub_chunk[-1]) < overlap else ""
                    sub_chunk = [last_s, s] if last_s else [s]
                    sub_len = sum(len(x) for x in sub_chunk) + len(sub_chunk) - 1
                else:
                    sub_chunk.append(s)
                    sub_len += len(s) + 1
            if sub_chunk:
                chunks.append(" ".join(sub_chunk))
        else:
            if current_length + len(p_clean) + 2 > max_chunk_size and current_chunk:
                chunks.append("\n\n".join(current_chunk))
                # Overlap simple
                current_chunk = [p_clean]
                current_length = len(p_clean)
            else:
                current_chunk.append(p_clean)
                current_length += len(p_clean) + 2
                
    if current_chunk:
        chunks.append("\n\n".join(current_chunk))
        
    return [c.strip() for c in chunks if c.strip()]

def parse_doc_chunks(doc_info: Tuple[int, int, str, bool, str, str, str]) -> List[tuple]:
    """
    Parsea un documento y genera sus tuplas para la tabla chunks.
    doc_info: (res_id, id_origen, md_path, tiene_contenido, nro_resolucion, tipo_resolucion, sala)
    """
    res_id, id_origen, md_path, tiene_contenido, nro_res, tipo_res, sala = doc_info
    chunks = []
    
    if not os.path.exists(md_path):
        return chunks
        
    try:
        with open(md_path, "r", encoding="utf-8") as f:
            content = f.read()
    except Exception:
        return chunks
        
    # Extraer cuerpo (después de frontmatter)
    parts = content.split("---", 2)
    body = parts[2] if len(parts) >= 3 else content
    
    # 1. Fragmentar por headers en el cuerpo
    matches = list(HEADER_PATTERN.finditer(body))
    
    if not matches:
        # Fallback sin headers: todo el cuerpo limpio
        clean_body = body.strip()
        if clean_body:
            sub_chunks = recursive_split_text(clean_body, max_chunk_size=1500, overlap=200)
            for sc in sub_chunks:
                chunks.append((
                    res_id,
                    None,                       # ficha_id
                    'cuerpo_fallo',             # origen_chunk
                    'RESOLUCIÓN',               # seccion
                    sc,                         # texto
                    len(sc) // 4                # num_tokens_est
                ))
        return chunks
        
    for i, match in enumerate(matches):
        h_title = match.group(2).strip()
        h_upper = h_title.upper()
        
        # Omitir Información General y Fichas Doctrinales (se extraen directamente de la BD)
        if "INFORMACIÓN GENERAL" in h_upper or "INFORMACION GENERAL" in h_upper or "JURISPRUDENCIA Y DOCTRINA" in h_upper or h_upper.startswith("FICHA "):
            continue
            
        start_idx = match.end()
        end_idx = matches[i+1].start() if (i + 1 < len(matches)) else len(body)
        sec_text = body[start_idx:end_idx].strip()
        
        if not sec_text:
            continue
            
        # Normalizar nombre de sección
        sec_name = h_title
        if len(sec_name) > 120:
            sec_name = sec_name[:117] + "..."
            
        # Si la sección es manejable (<1800 caracteres), mantenerla entera
        if len(sec_text) <= 1800:
            chunks.append((
                res_id,
                None,
                'cuerpo_fallo',
                sec_name,
                f"[{sec_name}]\n{sec_text}",
                len(sec_text) // 4
            ))
        else:
            # Dividir secciones largas en sub-chunks con encabezado de contexto
            sub_parts = recursive_split_text(sec_text, max_chunk_size=1500, overlap=200)
            for idx_p, sp in enumerate(sub_parts, 1):
                chunk_header = f"[{sec_name} (Parte {idx_p}/{len(sub_parts)})]\n"
                full_sp = chunk_header + sp
                chunks.append((
                    res_id,
                    None,
                    'cuerpo_fallo',
                    sec_name,
                    full_sp,
                    len(full_sp) // 4
                ))
                
    return chunks

def main():
    start_time = time.time()
    print("1. Conectando a PostgreSQL y obteniendo resoluciones...", flush=True)
    
    with psycopg.connect(DB_URI) as conn:
        with conn.cursor() as cur:
            # Obtener resoluciones
            cur.execute("""
                SELECT id, id_origen, md_path, tiene_contenido, nro_resolucion, tipo_resolucion, sala
                FROM resoluciones
                ORDER BY id;
            """)
            docs = cur.fetchall()
            print(f"   -> {len(docs):,} resoluciones obtenidas de la base de datos.", flush=True)
            
            # Obtener fichas jurisprudenciales para crear chunks doctrinales
            print("2. Generando chunks doctrinales desde fichas_jurisprudenciales...", flush=True)
            cur.execute("""
                SELECT f.id, f.resolucion_id, f.numero_ficha, f.descriptor, f.restrictor,
                       f.tipo_jurisprudencia, f.ratio_decidendi, f.maxima, f.sintesis, f.precedente,
                       r.nro_resolucion, r.sala
                FROM fichas_jurisprudenciales f
                JOIN resoluciones r ON f.resolucion_id = r.id
                ORDER BY f.id;
            """)
            fichas = cur.fetchall()
            print(f"   -> {len(fichas):,} fichas doctrinales encontradas.", flush=True)

    # 1. Crear chunks de Fichas Doctrinales
    ficha_chunks = []
    for f in fichas:
        f_id, res_id, num_f, desc, rest, tipo_j, ratio, maxima, sintesis, prec, nro_res, sala = f
        
        # Construir chunk consolidado de doctrina
        parts = [f"### Ficha Doctrinal #{num_f} - Resolución {nro_res} ({sala or ''})"]
        if desc:
            parts.append(f"**Descriptor (Taxonomía):** {' / '.join(desc)}")
        if rest:
            parts.append(f"**Restrictor:** {rest}")
        if tipo_j:
            parts.append(f"**Tipo de Jurisprudencia:** {tipo_j}")
        if maxima:
            parts.append(f"**Máxima:**\n> {maxima}")
        if ratio:
            parts.append(f"**Ratio Decidendi:**\n{ratio}")
        if sintesis:
            parts.append(f"**Síntesis:**\n{sintesis}")
        if prec:
            parts.append(f"**Precedente:**\n{prec}")
            
        full_ficha_text = "\n\n".join(parts)
        
        # Si la ficha es compacta (lo habitual), va como 1 chunk
        if len(full_ficha_text) <= 2000:
            ficha_chunks.append((
                res_id,
                f_id,
                'ficha',
                f'Ficha {num_f}',
                full_ficha_text,
                len(full_ficha_text) // 4
            ))
        else:
            # Si tiene ratio muy largo, separar
            sub_splits = recursive_split_text(full_ficha_text, max_chunk_size=1500, overlap=200)
            for idx_s, ss in enumerate(sub_splits, 1):
                ficha_chunks.append((
                    res_id,
                    f_id,
                    'ficha',
                    f'Ficha {num_f} (Parte {idx_s})',
                    ss,
                    len(ss) // 4
                ))

    print(f"   -> Generados {len(ficha_chunks):,} chunks doctrinales.", flush=True)

    # 2. Parsear el cuerpo de los 90.277 archivos Markdown en paralelo
    print("3. Parseando cuerpo de 90,277 archivos Markdown con multihilo...", flush=True)
    body_chunks = []
    
    with ThreadPoolExecutor(max_workers=24) as executor:
        for result in executor.map(parse_doc_chunks, docs, chunksize=1000):
            if result:
                body_chunks.extend(result)
                
    total_chunks = ficha_chunks + body_chunks
    print(f"   -> Generados {len(body_chunks):,} chunks del cuerpo procesal.", flush=True)
    print(f"   -> TOTAL CHUNKS A INSERTAR: {len(total_chunks):,}", flush=True)

    # 3. Inserción masiva en la tabla chunks en PostgreSQL
    print("4. Insertando chunks en PostgreSQL (batches de 10,000)...", flush=True)
    insert_chunk_sql = """
        INSERT INTO chunks (
            resolucion_id, ficha_id, origen_chunk, seccion, texto, num_tokens_est
        ) VALUES (
            %s, %s, %s, %s, %s, %s
        );
    """
    
    batch_size = 10000
    with psycopg.connect(DB_URI) as conn:
        with conn.cursor() as cur:
            # Limpiar tabla previa
            cur.execute("TRUNCATE TABLE chunks RESTART IDENTITY CASCADE;")
            conn.commit()
            
            for i in range(0, len(total_chunks), batch_size):
                batch = total_chunks[i:i + batch_size]
                cur.executemany(insert_chunk_sql, batch)
                conn.commit()
                print(f"   -> Insertados {min(i + batch_size, len(total_chunks)):,}/{len(total_chunks):,} chunks...", flush=True)

    total_time = time.time() - start_time
    print("\n" + "="*80)
    print("CHUNK E INSERCIÓN EN POSTGRESQL FINALIZADOS EXITOSAMENTE")
    print("="*80)
    print(f"Total Chunks en Base de Datos: {len(total_chunks):,}")
    print(f"  - Chunks Doctrinales (Fichas): {len(ficha_chunks):,}")
    print(f"  - Chunks del Cuerpo Procesal: {len(body_chunks):,}")
    print(f"Tiempo Total: {total_time:.2f} segundos ({len(total_chunks) / total_time:.1f} chunks/s)")

if __name__ == "__main__":
    main()

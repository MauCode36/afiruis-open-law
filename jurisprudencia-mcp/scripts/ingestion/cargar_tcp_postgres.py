#!/usr/bin/env python3
"""
Script de Carga Masiva Ultra-Rápida de Jurisprudencia del TCP Bolivia en PostgreSQL.
Puebla 'resoluciones', 'fichas_jurisprudenciales' y 'chunks' en segundos usando
ThreadPoolExecutor y batch executemany con transacciones optimizadas.

Uso:
    python scripts/cargar_tcp_postgres.py --input-dir data/tcp_fichas
"""

import argparse
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional
import psycopg
from psycopg.types.json import Jsonb

DEFAULT_DB_URI = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5434/jurisprudencia_db")


def infer_sala_from_nro(nro_res: str) -> str:
    """Infiere la Sala del Tribunal Constitucional a partir del sufijo de la resolución."""
    nro_upper = nro_res.upper()
    if "-S1" in nro_upper:
        return "Sala Primera"
    elif "-S2" in nro_upper:
        return "Sala Segunda"
    elif "-S3" in nro_upper:
        return "Sala Tercera"
    elif "-S4" in nro_upper:
        return "Sala Cuarta"
    elif "-CDP" in nro_upper:
        return "Comisión de Admisión / Pleno"
    elif "-L" in nro_upper or "-SL" in nro_upper:
        return "Sala Liquidadora Transitoria"
    elif "-O" in nro_upper:
        return "Sala Plena"
    elif "DCP" in nro_upper:
        return "Declaración Constitucional Plurinacional"
    elif "AC" in nro_upper:
        return "Auto Constitucional"
    return "Tribunal Constitucional Plurinacional"


def infer_proceso_from_text(text: str) -> str:
    """Infiere el tipo de acción tutelar o proceso constitucional a partir del texto de la ficha."""
    t_lower = text.lower()
    if "amparo constitucional" in t_lower or "acción de amparo" in t_lower:
        return "Acción de Amparo Constitucional"
    elif "acción de libertad" in t_lower or "hábeas corpus" in t_lower:
        return "Acción de Libertad"
    elif "acción popular" in t_lower:
        return "Acción Popular"
    elif "acción de cumplimiento" in t_lower:
        return "Acción de Cumplimiento"
    elif "protección de privacidad" in t_lower or "habeas data" in t_lower:
        return "Acción de Protección de Privacidad"
    elif "recurso directo de nulidad" in t_lower:
        return "Recurso Directo de Nulidad"
    elif "inconstitucionalidad" in t_lower:
        return "Acción de Inconstitucionalidad"
    elif "consulta" in t_lower:
        return "Consulta de Autoridad Indígena / Control Previo"
    return "Acción de Defensa Constitucional"


def build_consolidated_chunk_text(data: Dict[str, Any]) -> str:
    """
    Construye un texto enriquecido y estructurado que reúne la doctrina esencial de la ficha TCP
    para maximizar la precisión semántica y léxica.
    """
    sections = []
    
    nro = data.get("nro_resolucion", "").strip()
    tipo_j = data.get("tipo_jurisprudencia", "").strip()
    tipo_r = data.get("tipo_resolucion", "").strip()
    
    header = f"Resolución: {nro}"
    if tipo_r:
        header += f" | Tipo: {tipo_r}"
    if tipo_j:
        header += f" | Tipología: {tipo_j}"
    sections.append(header)
    
    titulacion = data.get("titulacion", "").strip()
    if titulacion:
        sections.append(f"TITULACIÓN (MÁXIMA):\n{titulacion}")
        
    ratio = data.get("ratio_decidendi", "").strip()
    if ratio:
        sections.append(f"RATIO DECIDENDI (DOCTRINA VINCULANTE):\n{ratio}")
        
    precedente = data.get("precedente_resolucion", "").strip()
    if precedente and precedente != ratio:
        sections.append(f"EXTRACTO DEL PRECEDENTE:\n{precedente}")
        
    problema = data.get("problema_juridico", "").strip()
    if problema:
        sections.append(f"SÍNTESIS DEL CASO:\n{problema}")
        
    indicativa = data.get("jurisprudencia_indicativa", "").strip()
    if indicativa:
        sections.append(f"JURISPRUDENCIA INDICATIVA:\n{indicativa}")
        
    linea = data.get("contextualizacion_linea", "").strip()
    if linea:
        sections.append(f"LÍNEA JURISPRUDENCIAL:\n{linea}")

    return "\n\n".join(sections)


def parse_tcp_file(file_path: str) -> Optional[Dict[str, Any]]:
    """Lee y valida un archivo JSON de ficha TCP."""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            
        if not data.get("nro_resolucion") or not data.get("id_ficha"):
            return None
        return data
    except Exception:
        return None


def main():
    parser = argparse.ArgumentParser(
        description="Carga e indexación masiva ultra-rápida de fichas del TCP en PostgreSQL."
    )
    parser.add_argument(
        "--input-dir",
        type=str,
        default="data/tcp_fichas",
        help="Directorio con archivos JSON del TCP (defecto: data/tcp_fichas)"
    )
    parser.add_argument(
        "--db-uri",
        type=str,
        default=DEFAULT_DB_URI,
        help=f"URI de conexión a PostgreSQL (defecto: {DEFAULT_DB_URI})"
    )
    args = parser.parse_args()

    input_path = Path(args.input_dir)
    if not input_path.exists():
        print(f"Error: El directorio '{input_path.resolve()}' no existe.")
        sys.exit(1)

    print("\n" + "=" * 75)
    print(" INGESTIÓN ULTRA-RÁPIDA DE JURISPRUDENCIA TCP EN POSTGRESQL")
    print("=" * 75)
    print(f" * Directorio de origen : {input_path.resolve()}")
    print(f" * Base de datos        : {args.db_uri.split('@')[-1]}")
    print("-" * 75)

    # 1. Escaneo de archivos
    t0 = time.time()
    all_files = [f.path for f in os.scandir(input_path) if f.name.endswith(".json")]
    print(f"1. Escaneados {len(all_files):,} archivos JSON en {time.time() - t0:.2f}s")

    if not all_files:
        print("[!] No hay archivos para procesar.")
        return

    # 2. Parseo concurrente en memoria RAM
    t_parse = time.time()
    parsed_items: List[Dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=24) as executor:
        for result in executor.map(parse_tcp_file, all_files, chunksize=500):
            if result:
                parsed_items.append(result)

    print(f"2. Parseados {len(parsed_items):,} documentos válidos en {time.time() - t_parse:.2f}s ({len(parsed_items)/(time.time()-t_parse):.1f} doc/s)")

    # 3. Preparación de tuplas para 'resoluciones'
    res_tuples = []
    for item in parsed_items:
        id_origen = item["id_ficha"]
        nro_res = item["nro_resolucion"]
        tipo_res = item.get("tipo_resolucion", "")
        gestion = item.get("gestion")
        fecha_emision = f"{gestion}-01-01" if gestion else None
        sala = infer_sala_from_nro(nro_res)
        materia = "Constitucional"
        
        raw_full_text = " ".join([
            item.get("titulacion", ""),
            item.get("problema_juridico", ""),
            item.get("ratio_decidendi", "")
        ])
        proceso = infer_proceso_from_text(raw_full_text)
        
        res_tuples.append((
            id_origen,              # id_origen
            'tcp',                  # fuente
            nro_res,                # nro_resolucion
            tipo_res,               # tipo_resolucion
            fecha_emision,          # fecha_emision
            sala,                   # sala
            materia,                # materia
            proceso,                # proceso
            1,                      # num_fichas
            item.get("url_ficha", ""), # md_path
            True,                   # tiene_contenido
            False                   # tiene_html
        ))

    # 4. Inserción por lotes en PostgreSQL
    print("3. Insertando en PostgreSQL...", flush=True)
    t_db = time.time()

    insert_res_sql = """
        INSERT INTO resoluciones (
            id_origen, fuente, nro_resolucion, tipo_resolucion,
            fecha_emision, sala, materia, proceso,
            num_fichas, md_path, tiene_contenido, tiene_html
        ) VALUES (
            %s, %s, %s, %s,
            %s, %s, %s, %s,
            %s, %s, %s, %s
        )
        ON CONFLICT (fuente, id_origen) DO UPDATE SET
            nro_resolucion = EXCLUDED.nro_resolucion,
            tipo_resolucion = EXCLUDED.tipo_resolucion,
            fecha_emision = EXCLUDED.fecha_emision,
            sala = EXCLUDED.sala,
            materia = EXCLUDED.materia,
            proceso = EXCLUDED.proceso,
            md_path = EXCLUDED.md_path;
    """

    batch_size = 4000
    with psycopg.connect(args.db_uri) as conn:
        with conn.cursor() as cur:
            # A. Insertar Resoluciones
            for i in range(0, len(res_tuples), batch_size):
                batch = res_tuples[i:i + batch_size]
                cur.executemany(insert_res_sql, batch)
                conn.commit()
                print(f"   -> Resoluciones: {min(i + batch_size, len(res_tuples)):,}/{len(res_tuples):,}...", flush=True)

            # B. Mapa id_origen -> resolucion_id en BD
            cur.execute("SELECT id, id_origen FROM resoluciones WHERE fuente = 'tcp';")
            res_id_map = {row[1]: row[0] for row in cur.fetchall()}

            # C. Preparar Fichas
            fichas_tuples = []
            for item in parsed_items:
                id_orig = item["id_ficha"]
                res_id = res_id_map.get(id_orig)
                if not res_id:
                    continue

                metadata_json = {
                    "url_ficha": item.get("url_ficha"),
                    "url_pdf": item.get("url_pdf"),
                    "contextualizacion_linea": item.get("contextualizacion_linea"),
                    "jurisprudencia_indicativa": item.get("jurisprudencia_indicativa"),
                    "estandar_mas_alto": item.get("estandar_mas_alto"),
                    "voto_disidente": item.get("voto_disidente"),
                    "palabras_clave": item.get("palabras_clave"),
                    "ramas_ids": item.get("ramas_ids"),
                    "gestion": item.get("gestion")
                }

                descriptors = []
                pk = item.get("palabras_clave", "")
                if pk:
                    descriptors = [p.strip() for p in pk.split(";") if p.strip()]
                if not descriptors and item.get("tipo_resolucion"):
                    descriptors = ["Constitucional", item.get("tipo_resolucion")]

                fichas_tuples.append((
                    res_id,
                    1,
                    descriptors,
                    item.get("titulacion", "")[:250],
                    item.get("tipo_jurisprudencia", ""),
                    item.get("ratio_decidendi", ""),
                    item.get("titulacion", ""),
                    item.get("problema_juridico", "") or item.get("sintesis_ratio", ""),
                    item.get("precedente_resolucion", ""),
                    Jsonb(metadata_json)
                ))

            # Limpiar fichas previas de TCP para evitar duplicados
            cur.execute("""
                DELETE FROM fichas_jurisprudenciales 
                WHERE resolucion_id IN (SELECT id FROM resoluciones WHERE fuente = 'tcp');
            """)
            conn.commit()

            insert_ficha_sql = """
                INSERT INTO fichas_jurisprudenciales (
                    resolucion_id, numero_ficha, descriptor, restrictor,
                    tipo_jurisprudencia, ratio_decidendi, maxima,
                    sintesis, precedente, metadata
                ) VALUES (
                    %s, %s, %s, %s,
                    %s, %s, %s,
                    %s, %s, %s
                );
            """
            for i in range(0, len(fichas_tuples), batch_size):
                batch = fichas_tuples[i:i + batch_size]
                cur.executemany(insert_ficha_sql, batch)
                conn.commit()
                print(f"   -> Fichas: {min(i + batch_size, len(fichas_tuples)):,}/{len(fichas_tuples):,}...", flush=True)

            # D. Mapa resolucion_id -> ficha_id
            cur.execute("""
                SELECT f.id, f.resolucion_id, r.id_origen
                FROM fichas_jurisprudenciales f
                JOIN resoluciones r ON f.resolucion_id = r.id
                WHERE r.fuente = 'tcp';
            """)
            ficha_id_map = {row[2]: (row[1], row[0]) for row in cur.fetchall()} # id_origen -> (resolucion_id, ficha_id)

            # E. Preparar Chunks
            chunks_tuples = []
            for item in parsed_items:
                id_orig = item["id_ficha"]
                mapping = ficha_id_map.get(id_orig)
                if not mapping:
                    continue
                res_id, ficha_id = mapping

                consolidated_text = build_consolidated_chunk_text(item)
                if consolidated_text.strip():
                    num_tokens = max(1, len(consolidated_text) // 4)
                    chunks_tuples.append((
                        res_id,
                        ficha_id,
                        'tcp_ficha',
                        'doctrina_constitucional',
                        consolidated_text,
                        num_tokens
                    ))

            # Limpiar chunks previos de TCP
            cur.execute("""
                DELETE FROM chunks 
                WHERE resolucion_id IN (SELECT id FROM resoluciones WHERE fuente = 'tcp');
            """)
            conn.commit()

            insert_chunk_sql = """
                INSERT INTO chunks (
                    resolucion_id, ficha_id, origen_chunk, seccion,
                    texto, num_tokens_est
                ) VALUES (
                    %s, %s, %s, %s,
                    %s, %s
                );
            """
            for i in range(0, len(chunks_tuples), batch_size):
                batch = chunks_tuples[i:i + batch_size]
                cur.executemany(insert_chunk_sql, batch)
                conn.commit()
                print(f"   -> Chunks creados: {min(i + batch_size, len(chunks_tuples)):,}/{len(chunks_tuples):,}...", flush=True)

    total_time = time.time() - t0
    print("\n" + "=" * 75)
    print(" INGESTIÓN FINALIZADA CON ÉXITO")
    print("=" * 75)
    print(f" * Resoluciones TCP : {len(res_tuples):,}")
    print(f" * Fichas TCP       : {len(fichas_tuples):,}")
    print(f" * Chunks TCP       : {len(chunks_tuples):,}")
    print(f" * Tiempo BD        : {time.time() - t_db:.2f} s")
    print(f" * Tiempo Total     : {total_time:.2f} s")
    print(f" * Rendimiento      : {len(parsed_items)/total_time:.1f} registros/segundo")
    print("=" * 75 + "\n")


if __name__ == "__main__":
    main()

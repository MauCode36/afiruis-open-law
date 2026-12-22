#!/usr/bin/env python3
"""
Script de carga masiva de alta velocidad de metadata relacional en PostgreSQL.
Puebla las tablas 'resoluciones' y 'fichas_jurisprudenciales' en segundos.
"""

import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional
from concurrent.futures import ThreadPoolExecutor
import psycopg

DB_URI = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5434/jurisprudencia_db")

def parse_date(date_str: Optional[str]) -> Optional[str]:
    if not date_str or not isinstance(date_str, str):
        return None
    date_str = date_str.strip()
    m = re.match(r'^(\d{1,2})[/-](\d{1,2})[/-](\d{4})$', date_str)
    if m:
        d, m_val, y = m.groups()
        try:
            return datetime(int(y), int(m_val), int(d)).strftime("%Y-%m-%d")
        except ValueError:
            return None
    m2 = re.match(r'^(\d{4})[/-](\d{1,2})[/-](\d{1,2})$', date_str)
    if m2:
        y, m_val, d = m2.groups()
        try:
            return datetime(int(y), int(m_val), int(d)).strftime("%Y-%m-%d")
        except ValueError:
            return None
    return None

def parse_descriptor(descriptor_str: Optional[str]) -> Optional[List[str]]:
    if not descriptor_str or not isinstance(descriptor_str, str):
        return None
    parts = [p.strip() for p in descriptor_str.split('/') if p.strip()]
    return parts if parts else None

def parse_single_file(fpath: str) -> Optional[Tuple[tuple, List[dict]]]:
    try:
        with open(fpath, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return None
        
    d = data.get("data", {})
    if not d:
        return None
        
    doc_id = d.get("id")
    if doc_id is None:
        return None
        
    nro_res = d.get("nro_resolucion") or "S/N"
    tipo_res = d.get("tipo_resolucion")
    fecha = parse_date(d.get("fecha_emision"))
    sala = d.get("sala")
    materia = d.get("materia")
    departamento = d.get("departamento")
    forma = d.get("formas_resoluciones")
    magistrado = d.get("magistrado")
    expediente = d.get("nro_expediente")
    demandante = d.get("demandante")
    demandado = d.get("demandado")
    proceso = d.get("procesos")
    tiene_html = bool(d.get("tiene_html", False))
    
    raw_content = d.get("contenido")
    tiene_contenido = bool(raw_content and isinstance(raw_content, str) and raw_content.strip())
    
    juris_list = d.get("jurisprudencia", [])
    if not isinstance(juris_list, list):
        juris_list = []
    num_fichas = len(juris_list)
    md_path = f"data/md/jurisprudencia_{doc_id}.md"
    
    res_tuple = (
        doc_id,              # id_origen
        'tsj',               # fuente
        nro_res,             # nro_resolucion
        tipo_res,            # tipo_resolucion
        fecha,               # fecha_emision
        sala,                # sala
        materia,             # materia
        departamento,        # departamento
        forma,               # forma_resolucion
        magistrado,          # magistrado
        expediente,          # nro_expediente
        demandante,          # demandante
        demandado,           # demandado
        proceso,             # proceso
        tiene_html,          # tiene_html
        tiene_contenido,     # tiene_contenido
        tiene_contenido,     # estructura_detectada
        num_fichas,          # num_fichas
        md_path              # md_path
    )
    
    fichas_list = []
    if num_fichas > 0:
        for idx, item in enumerate(juris_list, 1):
            fichas_list.append({
                "id_origen": doc_id,
                "numero_ficha": idx,
                "descriptor": parse_descriptor(item.get("descriptor")),
                "restrictor": item.get("restrictor"),
                "tipo_jurisprudencia": item.get("tipo_jurisprudencia"),
                "ratio_decidendi": item.get("ratio"),
                "maxima": item.get("maxima"),
                "sintesis": item.get("sintesis"),
                "precedente": item.get("precedente"),
            })
            
    return res_tuple, fichas_list

def main():
    start_time = time.time()
    json_dir = Path("data/json")
    all_files = [f.path for f in os.scandir(json_dir) if f.name.endswith(".json")]
    total_files = len(all_files)
    
    print(f"1. Leyendo y parseando {total_files:,} archivos JSON con multihilo...", flush=True)
    
    res_rows = []
    all_fichas = []
    
    with ThreadPoolExecutor(max_workers=24) as executor:
        for result in executor.map(parse_single_file, all_files, chunksize=500):
            if result:
                r_tuple, f_list = result
                res_rows.append(r_tuple)
                all_fichas.extend(f_list)
                
    read_time = time.time() - start_time
    print(f"   -> Parseados {len(res_rows):,} resoluciones y {len(all_fichas):,} fichas en {read_time:.2f}s ({len(res_rows)/read_time:.1f} doc/s)", flush=True)
    
    print(f"2. Insertando en PostgreSQL (batch pipeline)...", flush=True)
    db_start = time.time()
    
    insert_res_sql = """
        INSERT INTO resoluciones (
            id_origen, fuente, nro_resolucion, tipo_resolucion, fecha_emision,
            sala, materia, departamento, forma_resolucion, magistrado,
            nro_expediente, demandante, demandado, proceso, tiene_html,
            tiene_contenido, estructura_detectada, num_fichas, md_path
        ) VALUES (
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s
        )
        ON CONFLICT (id_origen) DO UPDATE SET
            nro_resolucion = EXCLUDED.nro_resolucion,
            tipo_resolucion = EXCLUDED.tipo_resolucion,
            fecha_emision = EXCLUDED.fecha_emision,
            sala = EXCLUDED.sala,
            materia = EXCLUDED.materia,
            departamento = EXCLUDED.departamento,
            forma_resolucion = EXCLUDED.forma_resolucion,
            magistrado = EXCLUDED.magistrado,
            nro_expediente = EXCLUDED.nro_expediente,
            demandante = EXCLUDED.demandante,
            demandado = EXCLUDED.demandado,
            proceso = EXCLUDED.proceso,
            tiene_html = EXCLUDED.tiene_html,
            tiene_contenido = EXCLUDED.tiene_contenido,
            estructura_detectada = EXCLUDED.estructura_detectada,
            num_fichas = EXCLUDED.num_fichas,
            md_path = EXCLUDED.md_path;
    """
    
    batch_size = 5000
    with psycopg.connect(DB_URI) as conn:
        with conn.cursor() as cur:
            # Batch insert resoluciones
            for i in range(0, len(res_rows), batch_size):
                batch = res_rows[i:i + batch_size]
                cur.executemany(insert_res_sql, batch)
                conn.commit()
                print(f"   -> Insertadas {min(i + batch_size, len(res_rows)):,}/{len(res_rows):,} resoluciones...", flush=True)
                
            print("   -> Obteniendo mapa de IDs relacionales...", flush=True)
            cur.execute("SELECT id, id_origen FROM resoluciones;")
            id_map = {row[1]: row[0] for row in cur.fetchall()}
            
            # Prepare fichas rows
            insert_ficha_sql = """
                INSERT INTO fichas_jurisprudenciales (
                    resolucion_id, numero_ficha, descriptor, restrictor,
                    tipo_jurisprudencia, ratio_decidendi, maxima, sintesis, precedente, metadata
                ) VALUES (
                    %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s
                );
            """
            fichas_rows = []
            for f in all_fichas:
                res_db_id = id_map.get(f["id_origen"])
                if res_db_id:
                    fichas_rows.append((
                        res_db_id,
                        f["numero_ficha"],
                        f["descriptor"],
                        f["restrictor"],
                        f["tipo_jurisprudencia"],
                        f["ratio_decidendi"],
                        f["maxima"],
                        f["sintesis"],
                        f["precedente"],
                        None
                    ))
                    
            print(f"3. Insertando {len(fichas_rows):,} fichas jurisprudenciales...", flush=True)
            cur.execute("TRUNCATE TABLE fichas_jurisprudenciales RESTART IDENTITY CASCADE;")
            for i in range(0, len(fichas_rows), batch_size):
                batch = fichas_rows[i:i + batch_size]
                cur.executemany(insert_ficha_sql, batch)
                conn.commit()
                print(f"   -> Insertadas {min(i + batch_size, len(fichas_rows)):,}/{len(fichas_rows):,} fichas...", flush=True)

    total_time = time.time() - start_time
    print("\n" + "="*80)
    print("CARGA DE METADATA RELACIONAL COMPLETADA CON ÉXITO")
    print("="*80)
    print(f"Resoluciones en BD: {len(res_rows):,}")
    print(f"Fichas Doctrinales en BD: {len(fichas_rows):,}")
    print(f"Tiempo Total: {total_time:.2f} segundos")

if __name__ == "__main__":
    main()

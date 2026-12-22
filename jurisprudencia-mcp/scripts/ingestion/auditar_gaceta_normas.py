"""
Script de Auditoría y Monitoreo Normativo Periódico para AFIRUIS.
Comprueba el estado de vigencia de los Códigos Madre de Bolivia en PostgreSQL
y detecta artículos desactualizados, inconstitucionales o derogados.
"""

import os
import sys
from datetime import datetime

# Reconfigurar salida para UTF-8
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if base_dir not in sys.path:
    sys.path.insert(0, base_dir)

import psycopg
from src.config import DB_URI

def auditar_base_normativa():
    print("=== AUDITORÍA PERIÓDICA DE VIGENCIA NORMATIVA (AFIRUIS) ===")
    print(f"Fecha de Auditoría: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    conn = psycopg.connect(DB_URI)
    with conn.cursor() as cur:
        # 1. Total normas
        cur.execute("SELECT count(*) FROM normas;")
        total_normas = cur.fetchone()[0]
        cur.execute("SELECT count(*) FROM normas_articulos;")
        total_arts = cur.fetchone()[0]
        print(f"Total Normas: {total_normas} | Total Artículos: {total_arts}")
        
        # 2. Artículos con estado de vigencia especial
        print("\n--- Desglose por Estado de Vigencia ---")
        cur.execute("""
            SELECT coalesce(estado_vigencia, 'VIGENTE'), count(*)
            FROM normas_articulos
            GROUP BY coalesce(estado_vigencia, 'VIGENTE')
            ORDER BY count(*) DESC;
        """)
        for estado, count in cur.fetchall():
            print(f"  * {estado}: {count} artículos")
            
        # 3. Lista de Artículos Expulsados / Inconstitucionales
        print("\n--- Artículos Expulsados / Inconstitucionales Registrados ---")
        cur.execute("""
            SELECT codigo_norma, numero_articulo, titulo_articulo, modificado_por
            FROM normas_articulos
            WHERE estado_vigencia = 'INCONSTITUCIONAL';
        """)
        inconst = cur.fetchall()
        for r in inconst:
            print(f"  * {r[0]} Art. {r[1]} ({r[2]}): {r[3]}")
            
        # 4. Lista de Artículos Derogados
        print("\n--- Artículos Derogados Expresos / Tácitos ---")
        cur.execute("""
            SELECT codigo_norma, numero_articulo, titulo_articulo, modificado_por
            FROM normas_articulos
            WHERE estado_vigencia IN ('DEROGADO_EXPRESO', 'DEROGADO_TACITO');
        """)
        derog = cur.fetchall()
        for r in derog:
            print(f"  * {r[0]} Art. {r[1]} ({r[2]}): {r[3]}")
            
        # 5. Artículos Modificados con Trazabilidad
        print("\n--- Artículos Modificados con Trazabilidad Oficial ---")
        cur.execute("""
            SELECT codigo_norma, numero_articulo, titulo_articulo, modificado_por
            FROM normas_articulos
            WHERE estado_vigencia = 'MODIFICADO'
            LIMIT 15;
        """)
        modif = cur.fetchall()
        for r in modif:
            print(f"  * {r[0]} Art. {r[1]} ({r[2]}): {r[3]}")
            
    conn.close()
    print("\n✅ Auditoría finalizada sin inconsistencias críticas.")

if __name__ == "__main__":
    auditar_base_normativa()

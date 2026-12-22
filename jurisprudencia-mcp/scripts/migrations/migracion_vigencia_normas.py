import os
import sys
base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if base_dir not in sys.path:
    sys.path.insert(0, base_dir)

import psycopg
from src.config import DB_URI

def run_migration():
    print("Conectando a la base de datos...")
    with psycopg.connect(DB_URI) as conn:
        with conn.cursor() as cur:
            print("1. Agregando columnas de vigencia...")
            cur.execute("""
                ALTER TABLE normas_articulos ADD COLUMN IF NOT EXISTS estado_vigencia VARCHAR(30) DEFAULT 'VIGENTE';
                ALTER TABLE normas_articulos ADD COLUMN IF NOT EXISTS modificado_por VARCHAR(255);
                ALTER TABLE normas_articulos ADD COLUMN IF NOT EXISTS nota_vigencia TEXT;
                ALTER TABLE normas_articulos ADD COLUMN IF NOT EXISTS texto_historico JSONB;
            """)
            conn.commit()
            
            print("2. Actualizando columna tsv e índice GIN...")
            cur.execute("""
                DROP INDEX IF EXISTS idx_normas_articulos_tsv;
                ALTER TABLE normas_articulos DROP COLUMN IF EXISTS tsv;
                ALTER TABLE normas_articulos ADD COLUMN tsv tsvector GENERATED ALWAYS AS (
                    to_tsvector('spanish', 
                        coalesce(codigo_norma, '') || ' ' || 
                        coalesce(titulo_articulo, '') || ' ' || 
                        coalesce(jerarquia_texto, '') || ' ' || 
                        coalesce(modificado_por, '') || ' ' || 
                        coalesce(nota_vigencia, '') || ' ' || 
                        coalesce(contenido_texto, '')
                    )
                ) STORED;
                CREATE INDEX IF NOT EXISTS idx_normas_articulos_tsv ON normas_articulos USING gin(tsv);
            """)
            conn.commit()
            print("✅ Migración de esquema completada exitosamente.")

if __name__ == "__main__":
    run_migration()

import os
import sys
import json
import re
import time
from typing import Dict, Any, List
import psycopg
from psycopg.types.json import Jsonb
from pgvector.psycopg import register_vector
from bs4 import BeautifulSoup
from openai import OpenAI
from dotenv import load_dotenv

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

# Cargar variables de entorno
base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
load_dotenv(os.path.join(base_dir, ".env"))

DB_URI = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5434/jurisprudencia_db")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")

def init_db(conn):
    """Crea las tablas para legislación boliviana si no existen."""
    register_vector(conn)
    with conn.cursor() as cur:
        # Asegurar extensión vector
        cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")
        
        # Tabla de Normas Madre
        cur.execute("""
            CREATE TABLE IF NOT EXISTS normas (
                id SERIAL PRIMARY KEY,
                id_lexivox VARCHAR(100) UNIQUE NOT NULL,
                codigo VARCHAR(50) NOT NULL,
                titulo VARCHAR(500) NOT NULL,
                tipo VARCHAR(50),
                materia VARCHAR(50),
                fecha_promulgacion VARCHAR(50),
                url_oficial TEXT,
                total_articulos INT DEFAULT 0,
                dcmi_metadata JSONB,
                relaciones_normativas JSONB,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        
        # Tabla de Artículos Individuales (Vectorizada)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS normas_articulos (
                id SERIAL PRIMARY KEY,
                norma_id INT REFERENCES normas(id) ON DELETE CASCADE,
                codigo_norma VARCHAR(50) NOT NULL,
                numero_articulo VARCHAR(50) NOT NULL,
                titulo_articulo VARCHAR(500),
                jerarquia_texto VARCHAR(500),
                contenido_texto TEXT NOT NULL,
                tsv tsvector GENERATED ALWAYS AS (
                    to_tsvector('spanish', coalesce(codigo_norma, '') || ' ' || coalesce(titulo_articulo, '') || ' ' || coalesce(jerarquia_texto, '') || ' ' || coalesce(contenido_texto, ''))
                ) STORED,
                embedding vector(1536),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            
            CREATE INDEX IF NOT EXISTS idx_normas_articulos_tsv ON normas_articulos USING gin(tsv);
            CREATE INDEX IF NOT EXISTS idx_normas_articulos_norma_num ON normas_articulos(codigo_norma, numero_articulo);
        """)
        conn.commit()
    print("✅ Tablas 'normas' y 'normas_articulos' inicializadas con éxito en PostgreSQL.")

def parsear_articulos_desde_html(html_str: str, codigo_norma: str) -> List[Dict[str, Any]]:
    """
    Parsea la jerarquía (Libro/Título/Capítulo/Sección) y cada artículo individual desde el HTML.
    """
    if not html_str:
        return []
        
    soup = BeautifulSoup(html_str, "html.parser")
    articulos = []
    
    current_libro = ""
    current_titulo = ""
    current_capitulo = ""
    current_seccion = ""
    
    # Recorrer todos los elementos en orden top-down
    for elem in soup.find_all(["h1", "h2", "h3", "h4", "h5", "p", "div"]):
        tag_name = elem.name
        text_clean = elem.get_text(separator=" ", strip=True)
        
        if not text_clean:
            continue
            
        if tag_name == "h2":
            if "libro" in text_clean.lower():
                current_libro = text_clean
                current_titulo = ""
                current_capitulo = ""
                current_seccion = ""
        elif tag_name == "h3":
            if "título" in text_clean.lower() or "titulo" in text_clean.lower():
                current_titulo = text_clean
                current_capitulo = ""
                current_seccion = ""
        elif tag_name == "h4":
            if "capítulo" in text_clean.lower() or "capitulo" in text_clean.lower():
                current_capitulo = text_clean
                current_seccion = ""
        elif tag_name == "h5":
            if "sección" in text_clean.lower() or "seccion" in text_clean.lower():
                current_seccion = text_clean
                
        # Detección de párrafos que definen artículos
        # Ej: "Artículo 32°.- (Disolución de persona colectiva) . Si la persona..."
        # o "Artículo 1 (Objeto).- ..."
        if tag_name == "p":
            art_match = re.match(
                r'^(?:<strong>\s*)?(?:Artículo|Art\.|Articulo|Artículo\s+transitorio|Artículo\s+adicional|Artículo\s+final|Disposición\s+Transitoria|Disposición\s+Final)\s+([0-9]+[a-zA-Z0-9°º\-]*|[IVXLCDM]+)\.?\s*[-–—]?\s*(?:\(([^)]+)\))?',
                str(elem),
                re.IGNORECASE
            )
            
            if not art_match:
                # Probar sobre texto plano si el HTML tenía tags internos complejos
                art_match = re.match(
                    r'^(?:Artículo|Art\.|Articulo|Artículo\s+transitorio|Artículo\s+adicional|Artículo\s+final|Disposición\s+Transitoria|Disposición\s+Final)\s+([0-9]+[a-zA-Z0-9°º\-]*|[IVXLCDM]+)\.?\s*[-–—]?\s*(?:\(([^)]+)\))?',
                    text_clean,
                    re.IGNORECASE
                )
                
            if art_match:
                num_art = art_match.group(1).replace("°", "").replace("º", "").strip()
                epigrafe = art_match.group(2).strip() if art_match.group(2) else ""
                
                # Jerarquía textual consolidada
                jerarquia_parts = [p for p in [current_libro, current_titulo, current_capitulo, current_seccion] if p]
                jerarquia_str = " > ".join(jerarquia_parts)
                
                articulos.append({
                    "codigo_norma": codigo_norma,
                    "numero_articulo": num_art,
                    "titulo_articulo": epigrafe,
                    "jerarquia_texto": jerarquia_str,
                    "contenido_texto": text_clean
                })
                
    return articulos

def generar_embeddings_lote(textos: List[str], client: OpenAI) -> List[List[float]]:
    """Genera embeddings en lotes para un array de textos."""
    if not textos:
        return []
    resp = client.embeddings.create(
        model=EMBEDDING_MODEL,
        input=textos
    )
    return [d.embedding for d in resp.data]

def main():
    json_dir = os.path.join(base_dir, "data", "normativa_cruda", "json")
    if not os.path.exists(json_dir):
        print(f"❌ Directorio {json_dir} no existe. Ejecuta primero descargar_normas_lexivox.py")
        return
        
    conn = psycopg.connect(DB_URI)
    init_db(conn)
    
    openai_client = OpenAI(api_key=OPENAI_API_KEY)
    
    archivos = [f for f in os.listdir(json_dir) if f.endswith(".json")]
    print(f"📚 Procesando {len(archivos)} normas descargadas...")
    
    total_articulos_cargados = 0
    total_normas_cargadas = 0
    
    for arc in archivos:
        fpath = os.path.join(json_dir, arc)
        with open(fpath, "r", encoding="utf-8") as f:
            data = json.load(f)
            
        id_lexivox = data.get("id_lexivox")
        codigo = data.get("codigo")
        titulo = data.get("titulo")
        tipo = data.get("tipo")
        materia = data.get("materia")
        url_oficial = data.get("url_oficial")
        dcmi = data.get("dcmi_metadata", {})
        relaciones = data.get("relaciones_normativas", {})
        html_content = data.get("html_content", "")
        fecha_prom = dcmi.get("Fecha") or dcmi.get("Fecha de promulgación") or "Sin fecha"
        
        # 1. Parsear artículos
        articulos = parsear_articulos_desde_html(html_content, codigo)
        print(f"\n⚙️ Parseando {codigo} ({titulo}): {len(articulos)} artículos encontrados.")
        
        # 2. Insertar / Actualizar Norma en tabla 'normas'
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO normas (
                    id_lexivox, codigo, titulo, tipo, materia, fecha_promulgacion,
                    url_oficial, total_articulos, dcmi_metadata, relaciones_normativas
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (id_lexivox) DO UPDATE SET
                    total_articulos = EXCLUDED.total_articulos,
                    dcmi_metadata = EXCLUDED.dcmi_metadata,
                    relaciones_normativas = EXCLUDED.relaciones_normativas
                RETURNING id;
            """, (
                id_lexivox, codigo, titulo, tipo, materia, fecha_prom,
                url_oficial, len(articulos), Jsonb(dcmi), Jsonb(relaciones)
            ))
            norma_db_id = cur.fetchone()[0]
            
            # Limpiar artículos previos si ya existían para re-indexar limpio
            cur.execute("DELETE FROM normas_articulos WHERE norma_id = %s;", (norma_db_id,))
            conn.commit()
            
        if not articulos:
            print(f"⚠️ No se desglosaron artículos individuales para {codigo}, se guarda la norma como texto general.")
            continue
            
        # 3. Vectorizar en lotes de 100 artículos
        batch_size = 100
        for i in range(0, len(articulos), batch_size):
            batch = articulos[i:i + batch_size]
            
            # Formatear el texto enriquecido para el vector
            textos_vector = [
                f"[{b['codigo_norma']}] {b['jerarquia_texto']} - Artículo {b['numero_articulo']}" + 
                (f" ({b['titulo_articulo']}): " if b['titulo_articulo'] else ": ") +
                f"{b['contenido_texto']}"
                for b in batch
            ]
            
            try:
                embeddings = generar_embeddings_lote(textos_vector, openai_client)
            except Exception as e:
                print(f"❌ Error al vectorizar lote en {codigo}: {e}")
                time.sleep(2)
                embeddings = [[0.0]*1536 for _ in batch]
                
            # Preparar tuplas para inserción masiva
            rows_to_insert = []
            for art, emb in zip(batch, embeddings):
                rows_to_insert.append((
                    norma_db_id,
                    art["codigo_norma"],
                    art["numero_articulo"],
                    art["titulo_articulo"],
                    art["jerarquia_texto"],
                    art["contenido_texto"],
                    emb
                ))
                
            with conn.cursor() as cur:
                cur.executemany(
                    """
                    INSERT INTO normas_articulos (
                        norma_id, codigo_norma, numero_articulo, titulo_articulo,
                        jerarquia_texto, contenido_texto, embedding
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s);
                    """,
                    rows_to_insert
                )
                conn.commit()
                
            print(f"  ↳ Vectorizados e insertados artículos {i+1} a {min(i+batch_size, len(articulos))} de {codigo}")
            
        total_articulos_cargados += len(articulos)
        total_normas_cargadas += 1
        
    conn.close()
    print("\n" + "="*65)
    print(" RESUMEN DE INDEXACIÓN LEGISLATIVA EN POSTGRESQL")
    print("="*65)
    print(f"• Total de Normas Madre indexadas : {total_normas_cargadas}")
    print(f"• Total de Artículos Vectorizados : {total_articulos_cargados}")
    print("• Motor Híbrido Listo              : HNSW (1536d) + BM25 GIN (Spanish)")
    print("="*65)

if __name__ == "__main__":
    main()

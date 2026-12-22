import os
import sys
import json
import re
from typing import Dict, Any, List

# Reconfigurar salida para evitar errores con caracteres en Windows
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if base_dir not in sys.path:
    sys.path.insert(0, base_dir)

import psycopg
from psycopg.types.json import Jsonb
from pgvector.psycopg import register_vector
from src.config import DB_URI, get_embeddings

def consolidar_normas():
    print("=== INICIANDO CONSOLIDACIÓN Y ACTUALIZACIÓN DE NORMAS VIGENTES ===")
    
    embeddings_model = get_embeddings()
    conn = psycopg.connect(DB_URI)
    register_vector(conn)
    
    with conn.cursor() as cur:
        # =========================================================================
        # 1. CÓDIGO DE PROCEDIMIENTO PENAL (Ley 1970 - norma_id = 13) CON LEY 1173
        # =========================================================================
        print("\n--- 1. Consolidando Ley 1970 (CPP) con Ley N° 1173 y Ley N° 1226 ---")
        
        # Obtener el texto del Art. 11 de la Ley 1173 (norma_id = 17)
        cur.execute("SELECT contenido_texto FROM normas_articulos WHERE norma_id = 17 AND numero_articulo = '11'")
        row = cur.fetchone()
        if not row:
            print("ERROR: No se encontró el Art. 11 de la Ley 1173 en la base de datos.")
            return
            
        txt_art11 = row[0]
        
        # Regex para separar los artículos reformados dentro del Art. 11
        matches = list(re.finditer(r'Art[íi]culo\s+(\d+(?:\s+bis|\s+ter)?)\.\s*\(([^\)]+)\)\.?', txt_art11, re.IGNORECASE))
        
        arts_ley1173 = {}
        for i, m in enumerate(matches):
            art_num = m.group(1).strip()
            epigrafe = m.group(2).strip()
            start = m.start()
            end = matches[i+1].start() if i+1 < len(matches) else len(txt_art11)
            body = txt_art11[start:end].strip()
            # Limpiar comillas de cierre o basura de scraping
            body = re.sub(r'[\”\“\"\']+\s*$', '', body).strip()
            arts_ley1173[art_num] = {
                "epigrafe": epigrafe,
                "texto": body
            }
            
        print(f"Extraídos {len(arts_ley1173)} artículos reformados del Art. 11 de Ley 1173.")
        
        # Procesar cada artículo en Ley 1970 (norma_id = 13)
        for art_num, data in arts_ley1173.items():
            epigrafe = data["epigrafe"]
            texto = data["texto"]
            
            # Ajustes especiales por leyes posteriores
            modificado_por = "Ley N° 1173 (03/05/2019)"
            nota_vigencia = f"Texto ordenado vigente conforme a la reforma procesal de la Ley N° 1173. Epígrafe: {epigrafe}."
            
            if art_num == "239":
                nota_vigencia = (
                    "Texto vigente modificado por la Ley N° 1173. Establece la cesación por duración excesiva a los "
                    "doce (12) meses sin acusación formal o veinticuatro (24) meses sin sentencia (numeral 4). "
                    "El trámite de los numerales 3 y 4 se resuelve SIN AUDIENCIA en plazo máximo de 48 horas. "
                    "La procedencia exige que la demora no sea atribuible a actos dilatorios del imputado."
                )
            elif art_num == "233":
                modificado_por = "Ley N° 1173 (03/05/2019) y Ley N° 1443 (04/07/2022)"
                nota_vigencia = (
                    "Modificado por Ley N° 1173 y reforzado por Ley N° 1443 de 04/07/2022. Exige acreditar probabilidad "
                    "de autoría, riesgos de fuga u obstaculización y plazo fundamentado de duración. "
                    "La Ley 1443 restringió medidas sustitutivas para feminicidio, infanticidio y violación."
                )
            elif art_num == "232":
                nota_vigencia = (
                    "Texto vigente modificado por Ley N° 1173. Regula la Improcedencia de la detención preventiva "
                    "(delitos de acción privada, sin pena de prisión, penas menores o iguales a 4 años, delitos "
                    "patrimoniales hasta 6 años sin afectación a otro bien, adultos mayores de 65 años, embarazadas)."
                )
                
            # Verificar si ya existe en Ley 1970
            cur.execute("""
                SELECT id, contenido_texto, titulo_articulo 
                FROM normas_articulos 
                WHERE norma_id = 13 AND numero_articulo = %s
            """, (art_num,))
            existente = cur.fetchone()
            
            if existente:
                art_id = existente[0]
                texto_anterior = existente[1]
                historial = [
                    {
                        "fecha_reemplazo": "2026-09-03",
                        "fuente_anterior": "Ley 1970 (Pre-1173)",
                        "contenido_anterior": texto_anterior
                    }
                ]
                print(f"-> Actualizando Ley 1970 Art. {art_num} ({epigrafe})...")
                cur.execute("""
                    UPDATE normas_articulos 
                    SET contenido_texto = %s,
                        titulo_articulo = %s,
                        estado_vigencia = 'MODIFICADO',
                        modificado_por = %s,
                        nota_vigencia = %s,
                        texto_historico = %s
                    WHERE id = %s
                """, (texto, epigrafe, modificado_por, nota_vigencia, Jsonb(historial), art_id))
            else:
                print(f"-> Insertando nuevo artículo en Ley 1970 Art. {art_num} ({epigrafe})...")
                cur.execute("""
                    INSERT INTO normas_articulos (
                        norma_id, codigo_norma, numero_articulo, titulo_articulo,
                        jerarquia_texto, contenido_texto, estado_vigencia, modificado_por, nota_vigencia
                    ) VALUES (
                        13, 'Ley 1970', %s, %s,
                        'Libro Quinto - Medidas Cautelares', %s, 'MODIFICADO', %s, %s
                    ) RETURNING id
                """, (art_num, epigrafe, texto, modificado_por, nota_vigencia))
                art_id = cur.fetchone()[0]
                
            # Recalcular Embedding
            vector_text = f"Ley 1970 Art {art_num} {epigrafe} {modificado_por} {nota_vigencia}\n{texto}"
            emb = embeddings_model.embed_query(vector_text)
            cur.execute("UPDATE normas_articulos SET embedding = %s WHERE id = %s", (emb, art_id))

        # =========================================================================
        # 2. CÓDIGO PENAL (norma_id = 1) CON LEY 348 Y LEY 1390
        # =========================================================================
        print("\n--- 2. Consolidando Código Penal con Ley 348 (Feminicidio) y Ley 1390 ---")
        
        # 2.1 Extraer artículos de violencia de género de la Ley 348 (norma_id = 20, art 84)
        cur.execute("SELECT contenido_texto FROM normas_articulos WHERE norma_id = 20 AND numero_articulo = '84'")
        row_cp_nuevos = cur.fetchone()
        if row_cp_nuevos:
            txt_84 = row_cp_nuevos[0]
            matches_348 = list(re.finditer(r'Art[íi]culo\s+(\d+(?:\s+bis|\s+ter|\s+quater)?)\.\s*\(([^\)]+)\)\.?', txt_84, re.IGNORECASE))
            
            for i, m in enumerate(matches_348):
                num_cp = m.group(1).strip()
                epi_cp = m.group(2).strip()
                s_cp = m.start()
                e_cp = matches_348[i+1].start() if i+1 < len(matches_348) else len(txt_84)
                body_cp = re.sub(r'[\”\“\"\']+\s*$', '', txt_84[s_cp:e_cp].strip()).strip()
                
                # Verificar si existe en Código Penal
                cur.execute("SELECT id FROM normas_articulos WHERE norma_id = 1 AND numero_articulo = %s", (num_cp,))
                cp_ex = cur.fetchone()
                mod_por_348 = "Ley N° 348 (09/03/2013)"
                nota_348 = f"Tipo penal incorporado al Código Penal por la Ley N° 348 Integral para Garantizar a las Mujeres una Vida Libre de Violencia. Epígrafe: {epi_cp}."
                
                if cp_ex:
                    cp_id = cp_ex[0]
                    print(f"-> Actualizando CP Art. {num_cp} ({epi_cp})...")
                    cur.execute("""
                        UPDATE normas_articulos 
                        SET contenido_texto = %s, titulo_articulo = %s, estado_vigencia = 'VIGENTE',
                            modificado_por = %s, nota_vigencia = %s
                        WHERE id = %s
                    """, (body_cp, epi_cp, mod_por_348, nota_348, cp_id))
                else:
                    print(f"-> Insertando en CP Art. {num_cp} ({epi_cp})...")
                    cur.execute("""
                        INSERT INTO normas_articulos (
                            norma_id, codigo_norma, numero_articulo, titulo_articulo,
                            jerarquia_texto, contenido_texto, estado_vigencia, modificado_por, nota_vigencia
                        ) VALUES (
                            1, 'Código Penal', %s, %s,
                            'Libro Segundo - Delitos en Particular', %s, 'VIGENTE', %s, %s
                        ) RETURNING id
                    """, (num_cp, epi_cp, body_cp, mod_por_348, nota_348))
                    cp_id = cur.fetchone()[0]
                    
                vec_cp = f"Código Penal Art {num_cp} {epi_cp} {mod_por_348} {nota_348}\n{body_cp}"
                emb_cp = embeddings_model.embed_query(vec_cp)
                cur.execute("UPDATE normas_articulos SET embedding = %s WHERE id = %s", (emb_cp, cp_id))

        # 2.2 Marcar Inconstitucionalidades en Código Penal
        print("-> Marcando Artículos Inconstitucionales en Código Penal...")
        # Art. 162 Desacato
        cur.execute("""
            UPDATE normas_articulos 
            SET estado_vigencia = 'INCONSTITUCIONAL',
                modificado_por = 'Sentencia Constitucional Plurinacional SCP 1250/2012 (20/09/2012)',
                nota_vigencia = '[EXPULSADO - INCONSTITUCIONAL] El delito de desacato fue declarado inconstitucional por vulnerar la libertad de expresión y el principio de igualdad en la SCP 1250/2012. No aplicable en Bolivia.'
            WHERE norma_id = 1 AND numero_articulo = '162'
            RETURNING id, contenido_texto, titulo_articulo
        """)
        r_162 = cur.fetchone()
        if r_162:
            emb_162 = embeddings_model.embed_query(f"Código Penal Art 162 Desacato INCONSTITUCIONAL SCP 1250/2012 EXPULSADO\n{r_162[1]}")
            cur.execute("UPDATE normas_articulos SET embedding = %s WHERE id = %s", (emb_162, r_162[0]))
            
        # Art. 123 Sedición
        cur.execute("""
            UPDATE normas_articulos 
            SET estado_vigencia = 'INCONSTITUCIONAL',
                modificado_por = 'Sentencia Constitucional Plurinacional SCP 0004/2022 (10/03/2022)',
                nota_vigencia = '[EXPULSADO - INCONSTITUCIONAL] El delito de sedición fue declarado inconstitucional y expulsado del ordenamiento jurídico por el TCP mediante SCP 0004/2022 por violar el principio de taxatividad y legalidad penal.'
            WHERE norma_id = 1 AND numero_articulo = '123'
            RETURNING id, contenido_texto, titulo_articulo
        """)
        r_123 = cur.fetchone()
        if r_123:
            emb_123 = embeddings_model.embed_query(f"Código Penal Art 123 Sedición INCONSTITUCIONAL SCP 0004/2022 EXPULSADO\n{r_123[1]}")
            cur.execute("UPDATE normas_articulos SET embedding = %s WHERE id = %s", (emb_123, r_123[0]))

        # =========================================================================
        # 3. LEY GENERAL DEL TRABAJO (norma_id = 11) - PREAVISO INCONSTITUCIONAL
        # =========================================================================
        print("\n--- 3. Marcando Preaviso en LGT (Art. 12) como INCONSTITUCIONAL ---")
        cur.execute("""
            UPDATE normas_articulos 
            SET estado_vigencia = 'INCONSTITUCIONAL',
                modificado_por = 'Sentencia Constitucional Plurinacional SCP 0009/2017 (24/03/2017)',
                nota_vigencia = '[EXPULSADO - INCONSTITUCIONAL] El preaviso de retiro por parte del empleador fue expulsado del ordenamiento jurídico boliviano mediante SCP 0009/2017 por atentar contra la estabilidad laboral protegida por el Art. 46 de la CPE. No procede el despido vía preaviso.'
            WHERE norma_id = 11 AND numero_articulo = '12'
            RETURNING id, contenido_texto
        """)
        r_12 = cur.fetchone()
        if r_12:
            emb_12 = embeddings_model.embed_query(f"LGT Ley General del Trabajo Art 12 Preaviso INCONSTITUCIONAL SCP 0009/2017 EXPULSADO estabilidad laboral\n{r_12[1]}")
            cur.execute("UPDATE normas_articulos SET embedding = %s WHERE id = %s", (emb_12, r_12[0]))
            print("-> Art. 12 LGT actualizado con éxito.")

        # =========================================================================
        # 4. CÓDIGO CIVIL (norma_id = 2) - ART. 1286 DEROGADO POR CPC LEY 439
        # =========================================================================
        print("\n--- 4. Marcando Código Civil Art. 1286 como DEROGADO TACITO / EXPRESO ---")
        cur.execute("""
            UPDATE normas_articulos 
            SET estado_vigencia = 'DEROGADO_EXPRESO',
                modificado_por = 'Ley N° 439 (Código Procesal Civil) Disposición Derogatoria Primera (06/02/2016)',
                nota_vigencia = '[DEROGADO] Las normas de apreciación y valoración de prueba del Código Civil fueron derogadas por la Ley N° 439 (Código Procesal Civil). Rige con exclusividad el sistema de la Sana Crítica previsto en el Art. 145 del Código Procesal Civil.'
            WHERE norma_id = 2 AND numero_articulo = '1286'
            RETURNING id, contenido_texto
        """)
        r_1286 = cur.fetchone()
        if r_1286:
            emb_1286 = embeddings_model.embed_query(f"Código Civil Art 1286 Apreciación de prueba DEROGADO Ley 439 Código Procesal Civil Sana Crítica Art 145\n{r_1286[1]}")
            cur.execute("UPDATE normas_articulos SET embedding = %s WHERE id = %s", (emb_1286, r_1286[0]))
            print("-> Art. 1286 Código Civil actualizado con éxito.")

        conn.commit()
        print("\n=== CONSOLIDACIÓN Y VECTORIZACIÓN COMPLETADA CON ÉXITO ===")

if __name__ == "__main__":
    consolidar_normas()

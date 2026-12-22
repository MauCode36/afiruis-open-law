#!/usr/bin/env python3
"""
Conversor de JSON a Markdown para Jurisprudencia (Sistema Génesis - TSJ Bolivia).
Diseñado para chunking y vectorización de alta precisión en arquitecturas RAG.

Características:
1. Extracción y normalización de YAML frontmatter con metadatos estructurados.
2. Doble ruta de detección de secciones judiciales (HTML y Texto Plano).
3. Headers internos semánticos (## VISTOS, ## CONSIDERANDO, ### I.1 Antecedentes, ## POR TANTO, etc.).
4. Iteración completa sobre todas las fichas de doctrina en data.jurisprudencia[] (Ficha 1 ... Ficha N).
5. Manejo limpio de campos nulos y registro de fallbacks / documentos sin contenido.
"""

import argparse
import html
import json
import os
import re
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Dict, Any, List, Tuple, Optional


# ==============================================================================
# PATRONES REGEX DE DETECCIÓN DE ENCABEZADOS JUDICIALES
# ==============================================================================

STANDALONE_PATTERNS = [
    # Roman numeral headings: I. ANTECEDENTES, I.- ANTECEDENTES:, I: ANTECEDENTES, I ANTECEDENTES
    r'^(?:[IVXLCDM]+(?:\.|\s*[-–:]|\.-|\.:|\s+))\s*(?:[A-ZÁÉÍÓÚÑ0-9\s.,;():/-]{3,120})[:.-]?$',
    # Sub-numeral headings: I.1. Antecedentes, I.1.- Antecedentes:, II.2.1 De la doctrina
    r'^(?:[IVXLCDM]+\.\d+(?:\.\d+)*(?:\.|\s*[-–:]|\.-|\.:|\s+)?|\b\d+\.\d+(?:\.|\s*[-–:]|\.-|\.:|\s+)?)\s*[A-ZÁÉÍÓÚÑa-záéíóúñ0-9\s.,;():/-]{3,120}[:.-]?$',
    # Standalone keywords on their own line
    r'^(?:V\s*I\s*S\s*T\s*O\s*S|VISTOS(?:\s+Y\s+CONSIDERANDO|\s+EN\s+SALA\s+PLENA)?)\s*[:.-]?$',
    r'^(?:C\s*O\s*N\s*S\s*I\s*D\s*E\s*R\s*A\s*N\s*D\s*O|CONSIDERANDO|RESULTANDO|R\s*E\s*S\s*U\s*L\s*T\s*A\s*N\s*D\s*O)(?:\s+[IVXLCDM]+|\s+ÚNICO|\s+UNICO|\s+PRIMERO|\s+SEGUNDO|\s+TERCERO|\s+CUARTO|\s+QUINTO|\s+SEXTO|\s+SÉPTIMO|\s+SEPTIMO|\s+OCTAVO)?\s*[:.-]?$',
    r'^(?:P\s*O\s*R\s+T\s*A\s*N\s*T\s*O|POR\s+TANTO|P\s*O\s*R\s+C\s*U\s*A\s*N\s*T\s*O|POR\s+CUANTO|FALLO|RESUELVE)\s*[:.-]?$',
    r'^(?:VOTO\s+DISIDENTE|VOTO\s+ACLARATORIO|VOTO\s+SALVADO|VOTO\s+EXPLICATIVO)(?:\s+DEL\s+MAGISTRADO.*|\s+DE\s+LA\s+MAGISTRADA.*)?\s*[:.-]?$',
    r'^(?:PRIMERO|SEGUNDO|TERCERO|CUARTO|QUINTO|SEXTO|SÉPTIMO|SEPTIMO|OCTAVO|NOVENO|DÉCIMO|DECIMO)\s*[-–:.]\s*(?:[A-ZÁÉÍÓÚÑa-záéíóúñ0-9\s.,;()/-]{0,80})$',
    r'^(?:ANTECEDENTES(?:\s+DEL\s+PROCESO|\s+DE\s+LA\s+IMPUGNACIÓN|\s+DEL\s+RECURSO)?|FUNDAMENTOS(?:\s+DE\s+LA\s+RESOLUCIÓN|\s+JURÍDICOS|\s+DE\s+DERECHO|\s+DE\s+LA\s+IMPUGNACIÓN)?|DOCTRINA(?:\s+APLICABLE|\s+Y\s+PRECEDENTES)?|VALORACIÓN(?:\s+JURÍDICA|\s+DEL\s+CASO)?|DE\s+LOS\s+HECHOS\s+QUE\s+MOTIVAN\s+LA\s+IMPUGNACION)\s*[:.-]?$'
]

INLINE_SPLIT_PATTERN = re.compile(
    r'^(?P<header>'
    r'V\s*I\s*S\s*T\s*O\s*S(?:\s*Y\s*C\s*O\s*N\s*S\s*I\s*D\s*E\s*R\s*A\s*N\s*D\s*O)?|VISTOS(?:\s+Y\s+CONSIDERANDO|\s+EN\s+SALA\s+PLENA)?|'
    r'C\s*O\s*N\s*S\s*I\s*D\s*E\s*R\s*A\s*N\s*D\s*O|CONSIDERANDO(?:\s+[IVXLCDM]+|\s+ÚNICO|\s+UNICO|\s+PRIMERO|\s+SEGUNDO|\s+TERCERO|\s+CUARTO|\s+QUINTO|\s+SEXTO|\s+SÉPTIMO|\s+SEPTIMO|\s+OCTAVO)?|'
    r'RESULTANDO|R\s*E\s*S\s*U\s*L\s*T\s*A\s*N\s*D\s*O(?:\s+[IVXLCDM]+|\s+ÚNICO|\s+UNICO)?|'
    r'P\s*O\s*R\s+T\s*A\s*N\s*T\s*O|POR\s+TANTO|P\s*O\s*R\s+C\s*U\s*A\s*N\s*T\s*O|POR\s+CUANTO|FALLO|RESUELVE|'
    r'VOTO\s+DISIDENTE|VOTO\s+ACLARATORIO|VOTO\s+SALVADO|VOTO\s+EXPLICATIVO'
    r')\s*[:.-]\s*(?P<rest>.+)$',
    re.IGNORECASE
)

STANDALONE_RE = re.compile('|'.join(f'(?:{p})' for p in STANDALONE_PATTERNS), re.IGNORECASE)


# ==============================================================================
# PARSERS DE CONTENIDO (HTML Y TEXTO PLANO)
# ==============================================================================

def process_text_blocks(raw_blocks: List[str]) -> Tuple[str, List[str]]:
    """
    Procesa bloques de texto/párrafos detectando encabezados y jerarquías.
    Retorna (cuerpo_markdown, lista_de_encabezados_detectados).
    """
    output_lines = []
    headers_detected = []
    
    for block in raw_blocks:
        b_clean = re.sub(r'[ \t]+', ' ', block).strip()
        if not b_clean:
            continue
            
        # 1. Encabezado en línea independiente
        if len(b_clean) <= 130 and STANDALONE_RE.match(b_clean):
            if re.match(r'^(?:[IVXLCDM]+\.\d+|\d+\.\d+)', b_clean):
                h_tag = "###"
            else:
                h_tag = "##"
            headers_detected.append(b_clean)
            output_lines.append(f"\n{h_tag} {b_clean}\n")
            continue
            
        # 2. Encabezado incrustado al inicio del párrafo ("POR TANTO: En mérito...")
        inline_match = INLINE_SPLIT_PATTERN.match(b_clean)
        if inline_match:
            header_raw = inline_match.group("header").strip()
            header_normalized = re.sub(r'\s+', ' ', header_raw).upper()
            rest_part = inline_match.group("rest").strip()
            
            headers_detected.append(header_normalized)
            output_lines.append(f"\n## {header_normalized}\n")
            if rest_part:
                output_lines.append(rest_part)
            continue
            
        # 3. Párrafo normal
        output_lines.append(b_clean)
        
    result_body = "\n\n".join(output_lines)
    result_body = re.sub(r'\n{3,}', '\n\n', result_body).strip()
    return result_body, headers_detected


def parse_html_content(raw_html: str) -> Tuple[str, List[str]]:
    """Ruta 1: Procesa contenido HTML estructurado extrayendo párrafos y tags relevantes."""
    if not raw_html:
        return "", []
    text = html.unescape(raw_html)
    text = re.sub(r'<\s*br\s*/?>', '\n', text, flags=re.IGNORECASE)
    
    paragraphs = re.findall(r'<p[^>]*>(.*?)</p>', text, flags=re.IGNORECASE | re.DOTALL)
    if not paragraphs:
        paragraphs = re.split(r'</?(?:div|p)[^>]*>', text, flags=re.IGNORECASE)
        
    raw_blocks = []
    for p in paragraphs:
        clean_p = re.sub(r'<[^>]+>', ' ', p).strip()
        if clean_p:
            raw_blocks.append(clean_p)
            
    return process_text_blocks(raw_blocks)


def parse_plain_content(raw_plain: str) -> Tuple[str, List[str]]:
    """Ruta 2: Procesa contenido en texto plano aplicando detector de líneas y encabezados."""
    if not raw_plain:
        return "", []
    lines = raw_plain.split('\n')
    return process_text_blocks(lines)


# ==============================================================================
# CONVERTIDOR PRINCIPAL JSON -> MARKDOWN
# ==============================================================================

def json_to_markdown(data_dict: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
    """
    Convierte el diccionario JSON de una jurisprudencia a un documento Markdown estructurado.
    Retorna (contenido_markdown, metadatos_de_auditoria).
    """
    d = data_dict.get("data", {})
    if not d:
        return "", {"status": "error_empty_data"}
        
    doc_id = d.get("id")
    nro_res = d.get("nro_resolucion") or "S/N"
    fecha = d.get("fecha_emision") or ""
    tipo_res = d.get("tipo_resolucion") or ""
    sala = d.get("sala") or ""
    materia = d.get("materia") or ""
    departamento = d.get("departamento") or ""
    forma = d.get("formas_resoluciones") or ""
    expediente = d.get("nro_expediente") or ""
    magistrado = d.get("magistrado") or ""
    demandante = d.get("demandante") or ""
    demandado = d.get("demandado") or ""
    proceso = d.get("procesos") or ""
    tiene_html = bool(d.get("tiene_html", False))
    
    raw_content = d.get("contenido")
    has_content = bool(raw_content and isinstance(raw_content, str) and raw_content.strip())
    
    # Procesamiento del cuerpo de resolución
    headers_detected = []
    body_md = ""
    branch = "no_content"
    
    if has_content:
        if tiene_html:
            body_md, headers_detected = parse_html_content(raw_content)
            branch = "html_detected" if headers_detected else "html_fallback"
        else:
            body_md, headers_detected = parse_plain_content(raw_content)
            branch = "plain_detected" if headers_detected else "plain_fallback"
            
    estructura_detectada = bool(headers_detected)
    juris_list = d.get("jurisprudencia", [])
    if not isinstance(juris_list, list):
        juris_list = []
    num_fichas = len(juris_list)
    
    # --- 1. YAML FRONTMATTER ---
    md = ["---"]
    md.append(f"id: {doc_id}")
    md.append(f'resolucion: "{nro_res}"')
    if expediente:
        md.append(f'expediente: "{expediente}"')
    if fecha:
        md.append(f'fecha_emision: "{fecha}"')
    if sala:
        md.append(f'sala: "{sala}"')
    if tipo_res:
        md.append(f'tipo_resolucion: "{tipo_res}"')
    if materia:
        md.append(f'materia: "{materia}"')
    if departamento:
        md.append(f'departamento: "{departamento}"')
    if forma:
        md.append(f'forma_resolucion: "{forma}"')
    if magistrado:
        md.append(f'magistrado: "{magistrado}"')
    if proceso:
        md.append(f'proceso: "{proceso}"')
    if demandante:
        md.append(f'demandante: "{demandante}"')
    if demandado:
        md.append(f'demandado: "{demandado}"')
        
    md.append(f"tiene_html: {str(tiene_html).lower()}")
    md.append(f"tiene_contenido: {str(has_content).lower()}")
    md.append(f"num_fichas_jurisprudencia: {num_fichas}")
    md.append(f"estructura_detectada: {str(estructura_detectada).lower()}")
    md.append("---\n")
    
    # --- 2. ENCABEZADO PRINCIPAL ---
    header_title = f"{tipo_res} {nro_res}".strip()
    if not header_title:
        header_title = f"Resolución {doc_id}"
    md.append(f"# {header_title}")
    
    # --- 3. INFORMACIÓN GENERAL ---
    md.append("\n## Información General\n")
    meta_bullets = [
        f"- **Fecha de Emisión:** {fecha}" if fecha else "",
        f"- **Tribunal / Sala:** {sala}" if sala else "",
        f"- **Materia:** {materia}" if materia else "",
        f"- **Departamento:** {departamento}" if departamento else "",
        f"- **Forma de Resolución:** {forma}" if forma else "",
        f"- **Expediente:** {expediente}" if expediente else "",
        f"- **Magistrado Relator:** {magistrado}" if magistrado else "",
        f"- **Proceso:** {proceso}" if proceso else "",
        f"- **Demandante:** {demandante}" if demandante else "",
        f"- **Demandado:** {demandado}" if demandado else "",
    ]
    md.append("\n".join([line for line in meta_bullets if line]))
    
    # --- 4. FICHAS JURISPRUDENCIALES (Iteración completa 1..N) ---
    if juris_list:
        md.append("\n\n## Jurisprudencia y Doctrina Aplicada\n")
        for i, item in enumerate(juris_list, 1):
            md.append(f"### Ficha {i}\n")
            
            tipo_j = item.get("tipo_jurisprudencia")
            descriptor = item.get("descriptor")
            restrictor = item.get("restrictor")
            maxima = item.get("maxima")
            ratio = item.get("ratio")
            sintesis = item.get("sintesis")
            precedente = item.get("precedente")
            
            if descriptor:
                md.append(f"- **Descriptor (Taxonomía):** {descriptor.strip()}")
            if restrictor:
                md.append(f"- **Restrictor:** {restrictor.strip()}")
            if tipo_j:
                md.append(f"- **Tipo de Jurisprudencia:** {tipo_j.strip()}")
                
            if ratio and ratio.strip():
                md.append(f"\n#### Ratio Decidendi\n{ratio.strip()}\n")
            if maxima and maxima.strip():
                md.append(f"\n#### Máxima\n> {maxima.strip()}\n")
            if sintesis and sintesis.strip():
                md.append(f"\n#### Síntesis\n{sintesis.strip()}\n")
            if precedente and precedente.strip():
                md.append(f"\n#### Precedente Invocado\n{precedente.strip()}\n")
            
            if i < len(juris_list):
                md.append("\n---\n")

    # --- 5. CUERPO DE LA RESOLUCIÓN CON HEADERS INTERNOS ---
    if has_content:
        # Si no se detectaron encabezados internos pero hay contenido, usamos sección fallback
        if not estructura_detectada:
            md.append("\n\n## Contenido de la Resolución\n")
            md.append(body_md)
        else:
            # Los headers ya vienen integrados como ## y ###
            md.append("\n\n" + body_md)
            
    final_md_text = "\n".join(md).strip() + "\n"
    
    audit_info = {
        "id": doc_id,
        "nro_resolucion": nro_res,
        "branch": branch,
        "has_content": has_content,
        "num_fichas": num_fichas,
        "headers_count": len(headers_detected),
        "headers": headers_detected,
        "tiene_html": tiene_html,
        "materia": materia
    }
    
    return final_md_text, audit_info


# ==============================================================================
# PROCESAMIENTO POR LOTES
# ==============================================================================

def process_single_file(json_file_path: Path, output_dir: Path) -> Dict[str, Any]:
    try:
        with open(json_file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            
        md_text, audit = json_to_markdown(data)
        doc_id = audit.get("id") or json_file_path.stem.split("_")[-1]
        
        # Guardar archivo .md en carpeta destino
        out_file = output_dir / f"jurisprudencia_{doc_id}.md"
        with open(out_file, "w", encoding="utf-8") as out_f:
            out_f.write(md_text)
            
        return audit
    except Exception as e:
        return {"id": json_file_path.stem, "status": "error", "error": str(e)}


def run_batch_conversion(
    json_files: List[Path],
    output_dir: Path,
    max_workers: int = 16,
    log_sin_contenido: Optional[Path] = None
) -> Dict[str, Any]:
    """Ejecuta la conversión en paralelo sobre la lista de archivos provista."""
    output_dir.mkdir(parents=True, exist_ok=True)
    start_time = time.time()
    
    total = len(json_files)
    print(f"Iniciando conversión de {total:,} archivos hacia '{output_dir}'...", flush=True)
    
    branch_counter = Counter()
    sin_contenido_list = []
    
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = [executor.submit(process_single_file, f, output_dir) for f in json_files]
        for idx, fut in enumerate(futures):
            res = fut.result()
            branch = res.get("branch", "unknown")
            branch_counter[branch] += 1
            
            if not res.get("has_content", True):
                sin_contenido_list.append(res)
                
            if (idx + 1) % 10000 == 0 or (idx + 1) == total:
                elapsed = time.time() - start_time
                rate = (idx + 1) / elapsed if elapsed > 0 else 0
                print(f"  Procesados {idx + 1:,}/{total:,} archivos ({rate:.1f} arch/s)...", flush=True)
                
    total_time = time.time() - start_time
    
    if log_sin_contenido and sin_contenido_list:
        with open(log_sin_contenido, "w", encoding="utf-8") as lf:
            lf.write(f"# Registro de documentos sin cuerpo de resolución ({len(sin_contenido_list)} archivos)\n")
            lf.write("# ID | Nro Resolucion | Fichas Jurisprudencia\n")
            for item in sin_contenido_list:
                lf.write(f"{item.get('id')} | {item.get('nro_resolucion')} | {item.get('num_fichas')} fichas\n")
        print(f"Registro guardado en: {log_sin_contenido}")
        
    report = {
        "total_archivos": total,
        "tiempo_segundos": round(total_time, 2),
        "velocidad_arch_seg": round(total / total_time, 2) if total_time > 0 else 0,
        "distribucion_ramas": dict(branch_counter),
        "sin_contenido_total": len(sin_contenido_list)
    }
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Conversor masivo de JSON de jurisprudencia a Markdown")
    parser.add_argument("--input_dir", default="data/json", help="Directorio con archivos JSON")
    parser.add_argument("--output_dir", default="data/md", help="Directorio de destino para archivos .md")
    parser.add_argument("--limit", type=int, default=None, help="Límite opcional de archivos a procesar")
    parser.add_argument("--workers", type=int, default=16, help="Número de hilos de trabajo")
    args = parser.parse_args()
    
    input_path = Path(args.input_dir)
    output_path = Path(args.output_dir)
    
    all_files = [f.path for f in os.scandir(input_path) if f.name.endswith(".json")]
    all_files = [Path(p) for p in all_files]
    
    if args.limit:
        all_files = all_files[:args.limit]
        
    log_file = Path("sin_contenido.txt")
    rep = run_batch_conversion(all_files, output_path, max_workers=args.workers, log_sin_contenido=log_file)
    print("\n" + "="*60)
    print("REPORTE DE CONVERSIÓN")
    print("="*60)
    print(json.dumps(rep, indent=2, ensure_ascii=False))

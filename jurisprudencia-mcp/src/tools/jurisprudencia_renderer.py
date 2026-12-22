"""
Módulo de Extracción y Renderizado de Jurisprudencia TSJ.
Permite recuperar el contenido bruto de los JSONs originales (HTML o Texto Plano),
normalizarlo a HTML semántico estilizado, y generar páginas web completas
para visualización interactiva y lectura de resoluciones judiciales.
"""

import html
import json
import re
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import psycopg

from src.config import DB_URI

# Directorios de datos
DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"
JSON_DIR = DATA_DIR / "json"
MD_DIR = DATA_DIR / "md"

# Patrones Regex para detección de encabezados judiciales en texto plano
STANDALONE_PATTERNS = [
    r'^(?:[IVXLCDM]+(?:\.|\s*[-–:]|\.-|\.:|\s+))\s*(?:[A-ZÁÉÍÓÚÑ0-9\s.,;():/-]{3,120})[:.-]?$',
    r'^(?:[IVXLCDM]+\.\d+(?:\.\d+)*(?:\.|\s*[-–:]|\.-|\.:|\s+)?|\b\d+\.\d+(?:\.|\s*[-–:]|\.-|\.:|\s+)?)\s*[A-ZÁÉÍÓÚÑa-záéíóúñ0-9\s.,;():/-]{3,120}[:.-]?$',
    r'^(?:V\s*I\s*S\s*T\s*O\s*S|VISTOS(?:\s+Y\s+CONSIDERANDO|\s+EN\s+SALA\s+PLENA)?)\s*[:.-]?$',
    r'^(?:C\s*O\s*N\s*S\s*I\s*D\s*E\s*R\s*A\s*N\s*D\s*O|CONSIDERANDO|RESULTANDO|R\s*E\s*S\s*U\s*L\s*T\s*A\s*N\s*D\s*O)(?:\s+[IVXLCDM]+|\s+ÚNICO|\s+UNICO|\s+PRIMERO|\s+SEGUNDO|\s+TERCERO|\s+CUARTO|\s+QUINTO|\s+SEXTO|\s+SÉPTIMO|\s+SEPTIMO|\s+OCTAVO)?\s*[:.-]?$',
    r'^(?:P\s*O\s*R\s+T\s*A\s*N\s*T\s*O|POR\s+TANTO|P\s*O\s*R\s+C\s*U\s*A\s*N\s*T\s*O|POR\s+CUANTO|FALLO|RESUELVE)\s*[:.-]?$',
    r'^(?:VOTO\s+DISIDENTE|VOTO\s+ACLARATORIO|VOTO\s+SALVADO|VOTO\s+EXPLICATIVO)(?:\s+DEL\s+MAGISTRADO.*|\s+DE\s+LA\s+MAGISTRADA.*)?\s*[:.-]?$',
    r'^(?:PRIMERO|SEGUNDO|TERCERO|CUARTO|QUINTO|SEXTO|SÉPTIMO|SEPTIMO|OCTAVO|NOVENO|DÉCIMO|DECIMO)\s*[-–:.]\s*(?:[A-ZÁÉÍÓÚÑa-záéíóúñ0-9\s.,;()/-]{0,80})$',
    r'^(?:ANTECEDENTES(?:\s+DEL\s+PROCESO|\s+DE\s+LA\s+IMPUGNACIÓN|\s+DEL\s+RECURSO)?|FUNDAMENTOS(?:\s+DE\s+LA\s+RESOLUCIÓN|\s+JURÍDICOS|\s+DE\s+DERECHO|\s+DE\s+LA\s+IMPUGNACIÓN)?|DOCTRINA(?:\s+APLICABLE|\s+Y\s+PRECEDENTES)?|VALORACIÓN(?:\s+JURÍDICA|\s+DEL\s+CASO)?|DE\s+LOS\s+HECHOS\s+QUE\s+MOTIVAN\s+LA\s+IMPUGNACION)\s*[:.-]?$'
]
STANDALONE_RE = re.compile('|'.join(f'(?:{p})' for p in STANDALONE_PATTERNS), re.IGNORECASE)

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

def convert_plain_to_semantic_html(plain_text: str) -> str:
    """Convierte texto judicial plano en HTML semántico estructurado."""
    if not plain_text:
        return "<p class='italic text-slate-400'>Sin contenido de resolución registrado.</p>"

    lines = [line.strip() for line in plain_text.splitlines() if line.strip()]
    html_parts = []

    for line in lines:
        if len(line) <= 130 and STANDALONE_RE.match(line):
            html_parts.append(
                f'<h3 class="judicial-heading text-lg font-bold text-amber-500 dark:text-amber-400 mt-6 mb-3 pb-1 border-b border-slate-200 dark:border-slate-700">{html.escape(line)}</h3>'
            )
            continue

        match = INLINE_SPLIT_PATTERN.match(line)
        if match:
            h = match.group('header').strip().upper()
            rest = match.group('rest').strip()
            html_parts.append(
                f'<h3 class="judicial-heading text-lg font-bold text-amber-500 dark:text-amber-400 mt-6 mb-3 pb-1 border-b border-slate-200 dark:border-slate-700">{html.escape(h)}</h3>'
            )
            if rest:
                html_parts.append(f'<p class="judicial-paragraph mb-3 text-justify leading-relaxed">{html.escape(rest)}</p>')
            continue

        html_parts.append(f'<p class="judicial-paragraph mb-3 text-justify leading-relaxed">{html.escape(line)}</p>')

    return "\n".join(html_parts)

def sanitize_and_format_native_html(raw_html: str) -> str:
    """Limpia estilos intrusivos de MS Word en HTML nativo preservando la estructura."""
    if not raw_html:
        return "<p class='italic text-slate-400'>Sin contenido HTML registrado.</p>"

    # Eliminar márgenes excesivos comunes en exportaciones de Word (ej. margin: 0 0 1600 0)
    cleaned = re.sub(r'margin:\s*0\s+0\s+\d{3,}\s+0;', 'margin-bottom: 1rem;', raw_html, flags=re.IGNORECASE)
    # Reemplazar fuentes rígidas por variables heredables
    cleaned = re.sub(r'font-family:[^;]+;', '', cleaned, flags=re.IGNORECASE)
    # Reemplazar font-size fijos excesivamente pequeños o grandes
    cleaned = re.sub(r'font-size:[^;]+;', '', cleaned, flags=re.IGNORECASE)

    # Asegurar estilos de párrafo justificado
    cleaned = re.sub(r'<p\b', '<p class="judicial-paragraph mb-3 text-justify leading-relaxed"', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'<div\b', '<div class="judicial-section"', cleaned, flags=re.IGNORECASE)

    return cleaned

def resolver_id_resolucion(
    identificador: str,
    sala: Optional[str] = None,
    materia: Optional[str] = None
) -> Optional[Tuple[int, int, str]]:
    """
    Resuelve cualquier identificador (ID numérico, ID de origen o Nro de Auto Supremo con cualquier variante)
    hacia una tupla (id_db, id_origen, nro_resolucion), desambiguando por sala o materia si se especifican.
    """
    if not identificador:
        return None

    identificador_str = str(identificador).strip()
    sala_filtro = f"%{sala.strip()}%" if sala else ""
    materia_filtro = f"%{materia.strip()}%" if materia else ""

    # 1. Si es puramente numérico, verificar si el archivo JSON existe directamente
    if identificador_str.isdigit():
        num_id = int(identificador_str)
        p = JSON_DIR / f"jurisprudencia_{num_id}.json"
        if p.exists():
            return num_id, num_id, f"ID_{num_id}"

    # 2. Extraer variantes de búsqueda (ej. 'AS/0558/2020' -> '0558/2020', '558/2020')
    search_terms = [identificador_str]
    clean_as = re.sub(r'^[A-Za-z\s/._-]+', '', identificador_str).strip()
    if clean_as and clean_as not in search_terms:
        search_terms.append(clean_as)

    # Variación de padding con ceros (ej. 558/2020 <-> 0558/2020 <-> 0058/2020)
    match_num_year = re.match(r'^(\d+)[/-](\d{4})', clean_as)
    if match_num_year:
        n_val, y_val = match_num_year.groups()
        search_terms.append(f"{n_val}/{y_val}")
        search_terms.append(f"{int(n_val):04d}/{y_val}")
        search_terms.append(f"AS/{int(n_val):04d}/{y_val}")
        search_terms.append(f"AS/{n_val}/{y_val}")

    # 3. Consultar en PostgreSQL con priorización exacta y desambiguación por sala
    try:
        with psycopg.connect(DB_URI, connect_timeout=3) as conn:
            with conn.cursor() as cur:
                for term in search_terms:
                    cur.execute("""
                        SELECT id, id_origen, nro_resolucion 
                        FROM resoluciones 
                        WHERE id_origen = %s 
                           OR id = %s 
                           OR nro_resolucion = %s
                           OR nro_resolucion ILIKE %s 
                           OR nro_resolucion ILIKE %s
                        ORDER BY 
                            (CASE WHEN %s != '' AND (sala ILIKE %s OR materia ILIKE %s) THEN 0 ELSE 1 END),
                            (nro_resolucion = %s) DESC, 
                            (nro_resolucion ILIKE %s) DESC
                        LIMIT 1;
                    """, (
                        int(term) if term.isdigit() else -1,
                        int(term) if term.isdigit() else -1,
                        term,
                        term,
                        f"%{term}%",
                        sala_filtro or materia_filtro,
                        sala_filtro or "%",
                        materia_filtro or "%",
                        term,
                        f"%{term}%"
                    ))
                    row = cur.fetchone()
                    if row:
                        return row[0], row[1], row[2]
    except Exception:
        pass

    # 4. Fallback: buscar si el archivo JSON existe con algún número extraído
    clean_num = re.sub(r'^\D+', '', identificador_str)
    if clean_num and clean_num.isdigit():
        p = JSON_DIR / f"jurisprudencia_{clean_num}.json"
        if p.exists():
            return int(clean_num), int(clean_num), f"ID_{clean_num}"

    return None


def extraer_resolucion_completa(
    identificador: str,
    sala: Optional[str] = None,
    materia: Optional[str] = None
) -> Optional[Dict[str, Any]]:
    """
    Extrae la resolución completa desde su JSON original y base de datos,
    generando los fragmentos en HTML limpio, Texto Plano y Markdown.
    """
    res_tuple = resolver_id_resolucion(identificador, sala, materia)
    if not res_tuple:
        return None

    res_db_id, id_origen, nro_res_db = res_tuple
    json_path = JSON_DIR / f"jurisprudencia_{id_origen}.json"

    data_dict = {}
    if json_path.exists():
        try:
            with open(json_path, "r", encoding="utf-8") as f:
                raw_json = json.load(f)
                data_dict = raw_json.get("data", {})
        except Exception:
            pass

    # Metadatos base
    doc_id = data_dict.get("id") or id_origen
    nro_resolucion = data_dict.get("nro_resolucion") or nro_res_db or f"AS/{id_origen}"
    tipo_resolucion = data_dict.get("tipo_resolucion") or "Auto Supremo"
    fecha_emision = data_dict.get("fecha_emision")
    sala = data_dict.get("sala") or "Tribunal Supremo de Justicia"
    materia = data_dict.get("materia") or "Civil"
    departamento = data_dict.get("departamento")
    forma_resolucion = data_dict.get("formas_resoluciones")
    magistrado = data_dict.get("magistrado") or "No especificado"
    demandante = data_dict.get("demandante")
    demandado = data_dict.get("demandado")
    proceso = data_dict.get("procesos")
    tiene_html = bool(data_dict.get("tiene_html", False))
    raw_content = data_dict.get("contenido") or ""

    # Determinar si el contenido tiene tags HTML reales
    has_html_tags = bool(re.search(r'<(?:p|div|span|br|h\d)\b', raw_content, re.IGNORECASE))
    contenido_tipo = "html" if (tiene_html or has_html_tags) else "plain"

    # Procesar parte HTML
    if contenido_tipo == "html":
        html_part = sanitize_and_format_native_html(raw_content)
        plain_text = re.sub(r'<[^>]+>', ' ', raw_content)
        plain_text = html.unescape(plain_text)
        plain_text = re.sub(r'[ \t]+', ' ', plain_text).strip()
    else:
        html_part = convert_plain_to_semantic_html(raw_content)
        plain_text = raw_content.strip()

    # Cargar o generar Markdown
    md_path = MD_DIR / f"jurisprudencia_{id_origen}.md"
    markdown_content = ""
    if md_path.exists():
        try:
            with open(md_path, "r", encoding="utf-8") as mf:
                markdown_content = mf.read()
        except Exception:
            pass

    # Extraer Fichas Doctrinales
    raw_fichas = data_dict.get("jurisprudencia", [])
    fichas = []
    if isinstance(raw_fichas, list):
        for idx, item in enumerate(raw_fichas, 1):
            fichas.append({
                "numero_ficha": idx,
                "descriptor": item.get("descriptor"),
                "restrictor": item.get("restrictor"),
                "tipo_jurisprudencia": item.get("tipo_jurisprudencia"),
                "ratio_decidendi": item.get("ratio"),
                "maxima": item.get("maxima"),
                "sintesis": item.get("sintesis"),
                "precedente": item.get("precedente")
            })

    link_oficial = f"https://jurisprudencia.tsj.bo/resolucion/{id_origen}"

    return {
        "id": doc_id,
        "id_origen": id_origen,
        "resolucion_db_id": res_db_id,
        "nro_resolucion": nro_resolucion,
        "tipo_resolucion": tipo_resolucion,
        "fecha_emision": fecha_emision,
        "sala": sala,
        "materia": materia,
        "departamento": departamento,
        "forma_resolucion": forma_resolucion,
        "magistrado": magistrado,
        "demandante": demandante,
        "demandado": demandado,
        "proceso": proceso,
        "tiene_html": tiene_html,
        "contenido_tipo": contenido_tipo,
        "html_part": html_part,
        "plain_text": plain_text,
        "markdown": markdown_content,
        "num_fichas": len(fichas),
        "fichas": fichas,
        "link_oficial": link_oficial
    }

def render_resolucion_html_view(doc: Dict[str, Any]) -> str:
    """
    Genera un documento HTML completo, interactivo y estilizado para visualizar
    la jurisprudencia, sus fichas doctrinales y su texto íntegro.
    """
    fichas_html = ""
    for f in doc.get("fichas", []):
        fichas_html += f"""
        <div class="bg-slate-50 dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700 rounded-xl p-4 mb-4 shadow-sm">
            <div class="flex items-center justify-between border-b border-slate-200 dark:border-slate-700 pb-2 mb-3">
                <span class="font-bold text-amber-600 dark:text-amber-400 text-sm">
                    <i class="fa-solid fa-bookmark mr-1.5"></i> Ficha {f.get('numero_ficha', 1)}: {html.escape(f.get('tipo_jurisprudencia') or 'Doctrina')}
                </span>
                <span class="text-xs px-2 py-0.5 rounded bg-indigo-100 dark:bg-indigo-950 text-indigo-700 dark:text-indigo-300 font-medium">
                    {html.escape(f.get('restrictor') or 'Sin restrictor')}
                </span>
            </div>
            {f'<p class="text-xs text-slate-500 dark:text-slate-400 mb-2"><strong>Taxonomía:</strong> {html.escape(f.get("descriptor") or "")}</p>' if f.get("descriptor") else ''}
            {f'<div class="mt-2 text-sm bg-white dark:bg-slate-900/60 p-3 rounded-lg border border-slate-200 dark:border-slate-700/60"><strong class="text-xs uppercase text-slate-400 block mb-1">Ratio Decidendi:</strong><p class="leading-relaxed text-slate-800 dark:text-slate-200">{html.escape(f.get("ratio_decidendi") or "")}</p></div>' if f.get("ratio_decidendi") else ''}
            {f'<div class="mt-2 text-sm bg-amber-50 dark:bg-amber-950/20 p-3 rounded-lg border border-amber-200 dark:border-amber-700/40"><strong class="text-xs uppercase text-amber-600 dark:text-amber-400 block mb-1">Máxima:</strong><blockquote class="italic text-slate-700 dark:text-slate-300">{html.escape(f.get("maxima") or "")}</blockquote></div>' if f.get("maxima") else ''}
            {f'<div class="mt-2 text-xs text-slate-600 dark:text-slate-400"><strong class="block mb-0.5">Síntesis:</strong>{html.escape(f.get("sintesis") or "")}</div>' if f.get("sintesis") else ''}
            {f'<div class="mt-2 text-xs text-slate-600 dark:text-slate-400"><strong class="block mb-0.5">Precedente:</strong>{html.escape(f.get("precedente") or "")}</div>' if f.get("precedente") else ''}
        </div>
        """

    page_html = f"""<!DOCTYPE html>
<html lang="es" class="dark">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{html.escape(doc.get('nro_resolucion', 'Resolución'))} - TSJ Bolivia | AFIRUIS</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <style>
        .judicial-paragraph {{ text-align: justify; text-justify: inter-word; line-height: 1.75; }}
        @media print {{
            .no-print {{ display: none !important; }}
            body {{ background: white; color: black; }}
        }}
    </style>
</head>
<body class="bg-slate-900 text-slate-100 min-h-screen font-sans antialiased p-4 md:p-8">
    <div class="max-w-4xl mx-auto bg-slate-800 border border-slate-700 rounded-2xl shadow-2xl overflow-hidden">
        
        <!-- Header Bar -->
        <div class="bg-gradient-to-r from-slate-900 via-slate-800 to-indigo-950 p-6 border-b border-slate-700">
            <div class="flex flex-wrap items-center justify-between gap-4 mb-3">
                <div class="flex items-center space-x-3">
                    <div class="w-10 h-10 rounded-xl bg-amber-500/20 border border-amber-500/30 flex items-center justify-center text-amber-400 font-bold">
                        <i class="fa-solid fa-scale-balanced text-lg"></i>
                    </div>
                    <div>
                        <h1 class="text-xl font-bold text-slate-100 tracking-tight">
                            {html.escape(doc.get('tipo_resolucion') or 'Resolución')} {html.escape(doc.get('nro_resolucion') or '')}
                        </h1>
                        <p class="text-xs text-slate-400">{html.escape(doc.get('sala') or 'Tribunal Supremo de Justicia')}</p>
                    </div>
                </div>
                
                <div class="flex items-center space-x-2 no-print">
                    <button onclick="window.print()" class="px-3 py-1.5 bg-slate-700 hover:bg-slate-600 text-xs rounded-lg text-slate-200 transition">
                        <i class="fa-solid fa-print mr-1"></i> Imprimir
                    </button>
                    <a href="{doc.get('link_oficial', '#')}" target="_blank" class="px-3 py-1.5 bg-indigo-600 hover:bg-indigo-500 text-xs rounded-lg text-white font-medium transition">
                        <i class="fa-solid fa-arrow-up-right-from-square mr-1"></i> TSJ Oficial
                    </a>
                </div>
            </div>
            
            <!-- Metadata Pills -->
            <div class="grid grid-cols-2 sm:grid-cols-4 gap-2 pt-3 border-t border-slate-700/60 text-xs">
                <div><span class="text-slate-400 block text-[10px] uppercase">Fecha:</span> <span class="font-semibold">{html.escape(str(doc.get('fecha_emision') or 'S/F'))}</span></div>
                <div><span class="text-slate-400 block text-[10px] uppercase">Materia:</span> <span class="font-semibold text-indigo-300">{html.escape(str(doc.get('materia') or 'Civil'))}</span></div>
                <div><span class="text-slate-400 block text-[10px] uppercase">Distrito:</span> <span class="font-semibold">{html.escape(str(doc.get('departamento') or 'Bolivia'))}</span></div>
                <div><span class="text-slate-400 block text-[10px] uppercase">Forma Fallo:</span> <span class="font-semibold text-amber-400">{html.escape(str(doc.get('forma_resolucion') or 'Emitido'))}</span></div>
            </div>
            
            {f'<div class="mt-3 pt-2 text-xs text-slate-400 border-t border-slate-700/40"><strong>Magistrado Relator:</strong> {html.escape(doc.get("magistrado") or "")} | <strong>Proceso:</strong> {html.escape(doc.get("proceso") or "Ordinario")}</div>' if doc.get("magistrado") else ''}
        </div>
        
        <!-- Doctrinal Analysis Section (if fichas exist) -->
        {f'''
        <div class="p-6 bg-slate-850 border-b border-slate-700">
            <h2 class="text-sm font-bold text-slate-300 uppercase tracking-wider mb-4 flex items-center">
                <i class="fa-solid fa-graduation-cap text-indigo-400 mr-2"></i> Doctrina & Fichas Jurisprudenciales ({len(doc.get('fichas', []))})
            </h2>
            {fichas_html}
        </div>
        ''' if doc.get("fichas") else ''}

        <!-- Resolution Full Body -->
        <div class="p-6 md:p-8 space-y-4 text-slate-200 text-sm leading-relaxed">
            <h2 class="text-sm font-bold text-slate-400 uppercase tracking-wider mb-4 pb-2 border-b border-slate-700 flex items-center">
                <i class="fa-solid fa-file-contract text-amber-400 mr-2"></i> Texto Íntegro de la Resolución
            </h2>
            
            <div class="resolution-content">
                {doc.get('html_part', '')}
            </div>
        </div>
        
    </div>
</body>
</html>
"""
    return page_html

"""
Script de descarga y auditoría de vigencia de los Códigos y Leyes Madre de Bolivia desde Lexivox.
Guarda copias en JSON y Markdown en data/normativa_cruda/
"""

import os
import sys
import json
import time
import re
from typing import Dict, Any, List
import httpx
from bs4 import BeautifulSoup

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

CATALOGO_NORMAS = [
    {
        "id_lexivox": "BO-CPE-20090207",
        "codigo": "CPE",
        "titulo": "Constitución Política del Estado",
        "tipo": "Constitución",
        "materia": "Constitucional",
        "url": "https://www.lexivox.org/norms/BO-CPE-20090207.html"
    },
    {
        "id_lexivox": "BO-L-N439",
        "codigo": "Ley 439",
        "titulo": "Código Procesal Civil",
        "tipo": "Código",
        "materia": "Civil",
        "url": "https://www.lexivox.org/norms/BO-L-N439.html"
    },
    {
        "id_lexivox": "BO-COD-DL12760B",
        "codigo": "Código Civil",
        "titulo": "Código Civil (Decreto Ley Nº 12760 / Ley Nº 1071)",
        "tipo": "Código",
        "materia": "Civil",
        "url": "https://www.lexivox.org/norms/BO-COD-DL12760B.html"
    },
    {
        "id_lexivox": "BO-COD-20101008",
        "codigo": "Código Penal",
        "titulo": "Código Penal (Texto Ordenado y Concordado)",
        "tipo": "Código",
        "materia": "Penal",
        "url": "https://www.lexivox.org/norms/BO-COD-20101008.html"
    },
    {
        "id_lexivox": "BO-L-1970",
        "codigo": "Ley 1970",
        "titulo": "Código de Procedimiento Penal",
        "tipo": "Código",
        "materia": "Penal",
        "url": "https://www.lexivox.org/norms/BO-L-1970.html"
    },
    {
        "id_lexivox": "BO-L-N1173",
        "codigo": "Ley 1173",
        "titulo": "Ley de Abreviación Procesal Penal y Fortalecimiento de la Lucha contra la Violencia a Niñas, Niños, Adolescentes y Mujeres",
        "tipo": "Ley Modificatoria",
        "materia": "Penal",
        "url": "https://www.lexivox.org/norms/BO-L-N1173.html"
    },
    {
        "id_lexivox": "BO-L-19390524",
        "codigo": "LGT",
        "titulo": "Ley General del Trabajo",
        "tipo": "Ley",
        "materia": "Laboral",
        "url": "https://www.lexivox.org/norms/BO-L-19390524.html"
    },
    {
        "id_lexivox": "BO-DS-224",
        "codigo": "DS 224",
        "titulo": "Reglamento de la Ley General del Trabajo (Decreto Supremo Nº 224)",
        "tipo": "Decreto Supremo",
        "materia": "Laboral",
        "url": "https://www.lexivox.org/norms/BO-DS-224.html"
    },
    {
        "id_lexivox": "BO-DS-28699",
        "codigo": "DS 28699",
        "titulo": "Decreto Supremo Nº 28699 (Estabilidad Laboral y Despido)",
        "tipo": "Decreto Supremo",
        "materia": "Laboral",
        "url": "https://www.lexivox.org/norms/BO-DS-28699.html"
    },
    {
        "id_lexivox": "BO-DS-N3770",
        "codigo": "DS 3770",
        "titulo": "Decreto Supremo Nº 3770 (Modificación de causales de despido y rebajas de sueldos)",
        "tipo": "Decreto Supremo",
        "materia": "Laboral",
        "url": "https://www.lexivox.org/norms/BO-DS-N3770.html"
    },
    {
        "id_lexivox": "BO-L-N603",
        "codigo": "Ley 603",
        "titulo": "Código de las Familias y del Proceso Familiar",
        "tipo": "Código",
        "materia": "Familia",
        "url": "https://www.lexivox.org/norms/BO-L-N603.html"
    },
    {
        "id_lexivox": "BO-L-N548",
        "codigo": "Ley 548",
        "titulo": "Código Niña, Niño y Adolescente",
        "tipo": "Código",
        "materia": "Familia",
        "url": "https://www.lexivox.org/norms/BO-L-N548.html"
    },
    {
        "id_lexivox": "BO-COD-DL14379",
        "codigo": "Código de Comercio",
        "titulo": "Código de Comercio (Decreto Ley Nº 14379)",
        "tipo": "Código",
        "materia": "Comercial",
        "url": "https://www.lexivox.org/norms/BO-COD-DL14379.html"
    },
    {
        "id_lexivox": "BO-L-N254",
        "codigo": "Ley 254",
        "titulo": "Código Procesal Constitucional",
        "tipo": "Código",
        "materia": "Constitucional",
        "url": "https://www.lexivox.org/norms/BO-L-N254.html"
    },
    {
        "id_lexivox": "BO-L-N25",
        "codigo": "Ley 025",
        "titulo": "Ley del Órgano Judicial",
        "tipo": "Ley",
        "materia": "Constitucional",
        "url": "https://www.lexivox.org/norms/BO-L-N25.html"
    },
    {
        "id_lexivox": "BO-L-2341",
        "codigo": "Ley 2341",
        "titulo": "Ley del Procedimiento Administrativo",
        "tipo": "Ley",
        "materia": "Administrativo",
        "url": "https://www.lexivox.org/norms/BO-L-2341.html"
    },
    {
        "id_lexivox": "BO-L-2492",
        "codigo": "Ley 2492",
        "titulo": "Código Tributario Boliviano",
        "tipo": "Código",
        "materia": "Tributario",
        "url": "https://www.lexivox.org/norms/BO-L-2492.html"
    },
    {
        "id_lexivox": "BO-L-N348",
        "codigo": "Ley 348",
        "titulo": "Ley Integral para Garantizar a las Mujeres una Vida Libre de Violencia",
        "tipo": "Ley",
        "materia": "Penal",
        "url": "https://www.lexivox.org/norms/BO-L-N348.html"
    },
    {
        "id_lexivox": "BO-L-N4",
        "codigo": "Ley 004",
        "titulo": "Ley de Lucha Contra la Corrupción, Enriquecimiento Ilícito e Investigación de Fortunas (Marcelo Quiroga Santa Cruz)",
        "tipo": "Ley",
        "materia": "Penal",
        "url": "https://www.lexivox.org/norms/BO-L-N4.html"
    }
]

def extraer_norma_lexivox(item: Dict[str, str], client: httpx.Client) -> Dict[str, Any]:
    url = item["url"]
    print(f"📥 Descargando: {item['titulo']} ({item['codigo']}) -> {url}")
    
    resp = client.get(url)
    if resp.status_code != 200:
        print(f"❌ Error HTTP {resp.status_code} al descargar {url}")
        return {}
        
    soup = BeautifulSoup(resp.text, "html.parser")
    
    # 1. Extraer Ficha Técnica DCMI
    dcmi_data = {}
    dcmi_table = soup.find("a", {"name": "dcmi"})
    if dcmi_table:
        parent_div = dcmi_table.find_parent("div", class_="norma")
        if parent_div:
            table = parent_div.find("table")
            if table:
                for row in table.find_all("tr"):
                    ths = row.find_all("th")
                    tds = row.find_all("td")
                    for th, td in zip(ths, tds):
                        k = th.get_text(strip=True)
                        v = td.get_text(strip=True)
                        if k and v:
                            dcmi_data[k] = v

    # 2. Extraer Relaciones Normativas (Véase también, Referencias, Deroga a)
    relaciones = {
        "vease_tambien": [],
        "referencias_a_esta_norma": [],
        "deroga_a": []
    }
    
    ref_anchor = soup.find("a", {"name": "references"})
    if ref_anchor:
        ref_div = ref_anchor.find_parent("div", class_="norma")
        if ref_div:
            for h2 in ref_div.find_all("h2"):
                section_title = h2.get_text(strip=True).lower()
                dl = h2.find_next_sibling("dl")
                if dl:
                    links = []
                    for dt in dl.find_all("dt"):
                        a_tag = dt.find("a")
                        if a_tag:
                            links.append({
                                "id_relacionada": dt.get_text(strip=True).split("]")[0].replace("[", "").strip(),
                                "titulo": a_tag.get_text(strip=True),
                                "url": a_tag.get("href", "")
                            })
                    if "véase" in section_title or "vease" in section_title:
                        relaciones["vease_tambien"] = links
                    elif "referencias" in section_title:
                        relaciones["referencias_a_esta_norma"] = links
                    elif "deroga" in section_title or "abroga" in section_title:
                        relaciones["deroga_a"] = links

    # 3. Extraer contenido principal
    # Limpiar scripts, estilos e iconos de navegación
    for tag in soup(["script", "style", "nav", "footer", "p.text-icons"]):
        tag.decompose()
        
    content_div = soup.find("div", class_="norma-cuerpo") or soup.find("div", id="content") or soup.find("div", class_="margen")
    
    # Extraer texto limpio y HTML estructurado
    html_raw = str(content_div) if content_div else ""
    texto_plano = content_div.get_text(separator="\n", strip=True) if content_div else ""

    return {
        "id_lexivox": item["id_lexivox"],
        "codigo": item["codigo"],
        "titulo": item["titulo"],
        "tipo": item["tipo"],
        "materia": item["materia"],
        "url_oficial": url,
        "dcmi_metadata": dcmi_data,
        "relaciones_normativas": relaciones,
        "html_content": html_raw,
        "texto_plano": texto_plano
    }

def main():
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    json_dir = os.path.join(base_dir, "data", "normativa_cruda", "json")
    md_dir = os.path.join(base_dir, "data", "normativa_cruda", "md")
    
    os.makedirs(json_dir, exist_ok=True)
    os.makedirs(md_dir, exist_ok=True)
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    
    resumen = []
    
    with httpx.Client(timeout=30.0, follow_redirects=True, headers=headers) as client:
        for item in CATALOGO_NORMAS:
            slug = item["id_lexivox"].replace("-", "_").lower()
            json_path = os.path.join(json_dir, f"{slug}.json")
            md_path = os.path.join(md_dir, f"{slug}.md")
            
            data = extraer_norma_lexivox(item, client)
            if not data:
                continue
                
            # Guardar JSON completo con metadatos y HTML
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
                
            # Guardar Markdown limpio para lectura humana
            with open(md_path, "w", encoding="utf-8") as f:
                f.write(f"# {data['titulo']}\n\n")
                f.write(f"**Identificador Lexivox:** {data['id_lexivox']}  \n")
                f.write(f"**Materia:** {data['materia']} | **Tipo:** {data['tipo']}  \n")
                f.write(f"**Fuente Oficial:** [{data['url_oficial']}]({data['url_oficial']})\n\n")
                
                if data["dcmi_metadata"]:
                    f.write("### Ficha Técnica\n")
                    for k, v in data["dcmi_metadata"].items():
                        f.write(f"- **{k}:** {v}\n")
                    f.write("\n")
                    
                if any(data["relaciones_normativas"].values()):
                    f.write("### Relaciones Normativas & Modificaciones\n")
                    if data["relaciones_normativas"]["deroga_a"]:
                        f.write(f"- **Deroga/Abroga a:** {', '.join(r['titulo'] for r in data['relaciones_normativas']['deroga_a'])}\n")
                    if data["relaciones_normativas"]["referencias_a_esta_norma"]:
                        f.write(f"- **Leyes que modifican/hacen referencia a esta norma:** {len(data['relaciones_normativas']['referencias_a_esta_norma'])} normas registradas.\n")
                    f.write("\n---\n\n")
                    
                f.write("### Texto Normativo\n\n")
                f.write(data["texto_plano"])
                
            num_ref = len(data["relaciones_normativas"]["referencias_a_esta_norma"])
            resumen.append({
                "codigo": data["codigo"],
                "titulo": data["titulo"],
                "tamano_kb": round(len(data["texto_plano"]) / 1024, 1),
                "reformas_posteriores_detectadas": num_ref
            })
            print(f"✅ Guardado: {data['codigo']} ({round(len(data['texto_plano']) / 1024, 1)} KB | {num_ref} reformas registradas)")
            time.sleep(1.0)
            
    print("\n" + "="*60)
    print(" RESUMEN DE DESCARGA DE LEGISLACIÓN BOLIVIANA")
    print("="*60)
    for r in resumen:
        print(f"• {r['codigo']:<15} | {r['tamano_kb']:>6.1f} KB | Reformas ref: {r['reformas_posteriores_detectadas']}")
    print("="*60)

if __name__ == "__main__":
    main()

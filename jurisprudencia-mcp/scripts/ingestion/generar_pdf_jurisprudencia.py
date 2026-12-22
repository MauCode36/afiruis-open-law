import json
import urllib.request
import ssl
import sys
import re
from pathlib import Path
from fpdf import FPDF

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
FONTS_DIR = ROOT_DIR / "assets" / "fonts"


def fetch_jurisprudencia(jurisprudencia_id):
    url = f"https://apigenesis.tsj.bo/api/v1/jurisprudencia/{jurisprudencia_id}"
    headers = {
        "Accept": "application/json, text/plain, */*",
        "Apikey": "CiAYFxnN4GwYgtDv+0jo8MSm1VuTZ53ah8aJ2L8GkgI=",
        "Username": "buscadorgenesis",
        "Origin": "https://genesis.tsj.bo"
    }
    req = urllib.request.Request(url, headers=headers, method="GET")
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    with urllib.request.urlopen(req, context=ctx, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def extract_text_from_html(html):
    """Extrae texto plano con saltos de línea razonables desde HTML simple."""
    text = re.sub(r'<br\s*/?>', '\n', html, flags=re.IGNORECASE)
    text = re.sub(r'<p[^>]*>', '\n\n', text, flags=re.IGNORECASE)
    text = re.sub(r'</p>', '', text, flags=re.IGNORECASE)
    text = re.sub(r'<div[^>]*>', '\n', text, flags=re.IGNORECASE)
    text = re.sub(r'</div>', '\n', text, flags=re.IGNORECASE)
    text = re.sub(r'<li[^>]*>', '\n - ', text, flags=re.IGNORECASE)
    text = re.sub(r'</li>', '', text, flags=re.IGNORECASE)
    text = re.sub(r'<[^>]+>', '', text)
    # Normalizar espacios
    lines = text.split('\n')
    cleaned_lines = []
    for line in lines:
        line = line.strip()
        if line:
            cleaned_lines.append(line)
    return '\n\n'.join(cleaned_lines)


class JurisprudenciaPDF(FPDF):
    def __init__(self):
        super().__init__()
        # Fuentes Unicode ubicadas en assets/fonts/
        self.add_font("DejaVu", "", str(FONTS_DIR / "DejaVuSans.ttf"))
        self.add_font("DejaVu", "B", str(FONTS_DIR / "DejaVuSans-Bold.ttf"))
        self.add_font("DejaVu", "I", str(FONTS_DIR / "DejaVuSans-Oblique.ttf"))
        self.add_font("DejaVu", "BI", str(FONTS_DIR / "DejaVuSans-BoldOblique.ttf"))

    def header(self):
        self.set_font("DejaVu", "B", 12)
        self.set_text_color(0, 51, 102)
        self.cell(0, 10, "TRIBUNAL SUPREMO DE JUSTICIA - PLURINACIONAL DE BOLIVIA", new_x="LMARGIN", new_y="NEXT", align="C")
        self.set_font("DejaVu", "", 10)
        self.set_text_color(80, 80, 80)
        self.cell(0, 6, "Sistema Genesis - Jurisprudencia", new_x="LMARGIN", new_y="NEXT", align="C")
        self.ln(4)
        self.set_draw_color(0, 51, 102)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(6)

    def footer(self):
        self.set_y(-15)
        self.set_font("DejaVu", "I", 8)
        self.set_text_color(128, 128, 128)
        self.cell(0, 10, f"Pagina {self.page_no()}", align="C")

    def chapter_title(self, title):
        self.set_font("DejaVu", "B", 12)
        self.set_text_color(0, 51, 102)
        self.cell(0, 10, title, new_x="LMARGIN", new_y="NEXT", align="L")
        self.ln(2)

    def chapter_body(self, body):
        self.set_font("DejaVu", "", 10)
        self.set_text_color(30, 30, 30)
        self.multi_cell(0, 6, body)
        self.ln()

    def meta_line(self, label, value):
        start_x = self.get_x()
        start_y = self.get_y()
        label_width = 50
        value_x = start_x + label_width
        value_width = self.w - self.r_margin - value_x

        self.set_xy(start_x, start_y)
        self.set_font("DejaVu", "B", 10)
        self.set_text_color(0, 51, 102)
        self.cell(label_width, 6, label + ":", new_x="RIGHT", new_y="TOP")

        self.set_xy(value_x, start_y)
        self.set_font("DejaVu", "", 10)
        self.set_text_color(30, 30, 30)
        self.multi_cell(value_width, 6, value)

        # Asegurar que Y avance al menos una linea
        end_y = self.get_y()
        if end_y < start_y + 6:
            self.set_y(start_y + 6)
        else:
            self.set_y(end_y)


def generate_pdf(data, output_path):
    d = data.get("data", {})
    juris = d.get("jurisprudencia", [])
    juris_item = juris[0] if juris else {}

    pdf = JurisprudenciaPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # Portada / Metadatos
    pdf.chapter_title("Ficha de Jurisprudencia")

    pdf.meta_line("Resolucion", d.get("nro_resolucion", "N/A"))
    pdf.meta_line("Expediente", d.get("nro_expediente", "N/A"))
    pdf.meta_line("Fecha de Emision", d.get("fecha_emision", "N/A"))
    pdf.meta_line("Sala", d.get("sala", "N/A"))
    pdf.meta_line("Tipo de Resolucion", d.get("tipo_resolucion", "N/A"))
    pdf.meta_line("Forma", d.get("formas_resoluciones", "N/A"))
    pdf.meta_line("Magistrado", d.get("magistrado", "N/A"))
    pdf.meta_line("Materia", d.get("materia", "N/A"))
    pdf.meta_line("Departamento", d.get("departamento", "N/A"))
    pdf.meta_line("Demandante", d.get("demandante", "N/A"))
    pdf.meta_line("Demandado", d.get("demandado", "N/A"))
    pdf.ln(4)

    # Secciones de jurisprudencia
    if juris_item:
        pdf.set_draw_color(200, 200, 200)
        pdf.line(10, pdf.get_y(), 200, pdf.get_y())
        pdf.ln(4)

        if juris_item.get("maxima"):
            pdf.chapter_title("Maxima")
            pdf.chapter_body(juris_item["maxima"])

        if juris_item.get("sintesis"):
            pdf.chapter_title("Sintesis")
            pdf.chapter_body(juris_item["sintesis"])

        if juris_item.get("ratio"):
            pdf.chapter_title("Ratio decidendi")
            pdf.chapter_body(juris_item["ratio"])

        if juris_item.get("precedente"):
            pdf.chapter_title("Precedente")
            pdf.chapter_body(juris_item["precedente"])

        if juris_item.get("restrictor"):
            pdf.chapter_title("Restrictor")
            pdf.chapter_body(juris_item["restrictor"])

        if juris_item.get("tipo_jurisprudencia"):
            pdf.meta_line("Tipo de Jurisprudencia", juris_item["tipo_jurisprudencia"])

        if juris_item.get("descriptor"):
            pdf.meta_line("Descriptor", juris_item["descriptor"])

        pdf.ln(4)

    # Contenido completo
    contenido_html = d.get("contenido", "")
    if contenido_html:
        pdf.add_page()
        pdf.chapter_title("Contenido Completo de la Resolucion")
        texto_limpio = extract_text_from_html(contenido_html)
        pdf.chapter_body(texto_limpio)

    pdf.output(output_path)
    print(f"PDF generado exitosamente: {output_path}")


def main():
    if len(sys.argv) > 1:
        jurisprudencia_id = sys.argv[1]
    else:
        jurisprudencia_id = input("Ingrese el ID de la jurisprudencia (ej. 32424): ").strip()

    if not jurisprudencia_id:
        print("Debe proporcionar un ID de jurisprudencia.")
        sys.exit(1)

    print(f"Consultando jurisprudencia ID {jurisprudencia_id}...")
    data = fetch_jurisprudencia(jurisprudencia_id)

    if not data.get("success"):
        print("Error en la respuesta de la API:", data.get("message", "Desconocido"))
        sys.exit(1)

    output_path = f"jurisprudencia_{jurisprudencia_id}.pdf"
    generate_pdf(data, output_path)


if __name__ == "__main__":
    main()

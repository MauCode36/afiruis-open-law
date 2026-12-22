"""
Nodo de Verificación de Grounding (Grounding Check Node).
Audita que cada cita en la síntesis exista en los documentos recuperados
y emite el AIMessage correspondiente al historial de conversación.
"""

import re
from typing import Any, Dict

from langchain_core.messages import AIMessage

from src.state import LegalGraphState


def _extract_res_key(val: str) -> tuple[int, int] | None:
    """Extrae la tupla (numero, anio) normalizada ignorando ceros a la izquierda y sufijos."""
    if not val:
        return None
    m = re.search(r'(\d+)/(\d{4})', str(val))
    if m:
        try:
            return (int(m.group(1)), int(m.group(2)))
        except ValueError:
            return None
    return None

def grounding_check_node(state: LegalGraphState) -> Dict[str, Any]:
    """
    Verifica determinísticamente las citas en la síntesis contra las fuentes recuperadas
    utilizando normalización de tuplas numéricas (número, año) y agrega la respuesta al historial.
    """
    sintesis = state.get("sintesis", "")
    juris_results = state.get("jurisprudencia_results", [])
    analisis_results = state.get("analisis_estructurado", [])
    leyes_results = state.get("leyes_results", [])

    # 1. Extraer identificadores y tuplas numéricas válidas
    res_numeric_links = {}
    res_id_origen = {}

    for r in juris_results:
        nro = r.get("nro_resolucion")
        id_orig = r.get("id_origen")
        link = r.get("link_oficial") or (f"/api/v1/jurisprudencia/render?id={nro}" if nro else "https://jurisprudencia.tsj.bo")
        key = _extract_res_key(nro)
        if key:
            res_numeric_links[key] = link
            if id_orig:
                res_id_origen[key] = id_orig

    for a in analisis_results:
        nro_fuente = getattr(a, "nro_resolucion_fuente", None) if hasattr(a, "nro_resolucion_fuente") else (a.get("nro_resolucion_fuente") if isinstance(a, dict) else None)
        key_fuente = _extract_res_key(nro_fuente)
        if key_fuente and key_fuente not in res_numeric_links:
            res_numeric_links[key_fuente] = f"/api/v1/jurisprudencia/render?id={nro_fuente}" if nro_fuente else "https://jurisprudencia.tsj.bo"

        # Incluir fallos relacionados citados internamente
        fallos_rel = getattr(a, "fallos_relacionados", []) if hasattr(a, "fallos_relacionados") else (a.get("fallos_relacionados", []) if isinstance(a, dict) else [])
        for f_rel in fallos_rel:
            k_rel = _extract_res_key(f_rel)
            if k_rel and k_rel not in res_numeric_links:
                res_numeric_links[k_rel] = f"/api/v1/jurisprudencia/render?id={f_rel}" if f_rel else "https://jurisprudencia.tsj.bo"

    # 2. Buscar menciones de resoluciones en el texto de la síntesis (TSJ y TCP)
    found_citations_in_text = re.findall(
        r'\b(AS/\d+/\d{4}(?:-[A-Z0-9]+)?|Auto\s+Supremo\s+\d+/\d{4}(?:-[A-Z0-9]+)?|SCP\s+\d+/\d{4}(?:-[A-Z0-9]+)?|SC\s+\d+/\d{4}(?:-[A-Z0-9]+)?|DCP\s+\d+/\d{4}(?:-[A-Z0-9]+)?|AC\s+\d+/\d{4}(?:-[A-Z0-9]+)?|Auto\s+Constitucional\s+\d+/\d{4}(?:-[A-Z0-9]+)?)\b',
        sintesis,
        re.IGNORECASE
    )

    verified_citations = []
    hallucinated_citations = []

    for cite in found_citations_in_text:
        key = _extract_res_key(cite)
        if key and key in res_numeric_links:
            link = res_numeric_links[key]
            id_orig = res_id_origen.get(key)
            verified_citations.append({
                "cita": cite,
                "estado": "VERIFICADA",
                "link": link,
                "id_origen": id_orig
            })
        else:
            hallucinated_citations.append(cite)

    # Deduplicar citas no contrastadas
    seen_hallucinated = set()
    unique_hallucinated = []
    for h in hallucinated_citations:
        h_clean = h.strip()
        if h_clean not in seen_hallucinated:
            seen_hallucinated.add(h_clean)
            unique_hallucinated.append(h_clean)

    # 3. Formatear la respuesta final agregando la sección de Grounding
    grounding_passed = (len(unique_hallucinated) == 0)

    final_output = sintesis + "\n\n---\n### 🔍 Verificación de Grounding y Fuentes Oficiales\n"
    if verified_citations:
        final_output += "**Precedentes y Resoluciones Verificadas:**\n"
        seen_cites = set()
        for vc in verified_citations:
            c_key = _extract_res_key(vc["cita"]) or vc["cita"]
            if c_key not in seen_cites:
                seen_cites.add(c_key)
                link = vc.get("link", "")
                cita_upper = vc["cita"].upper()
                is_tcp = ("tcpbolivia.bo" in link) or any(cita_upper.startswith(p) for p in ["SCP", "SC ", "DCP", "AC "])
                portal_name = "Portal TCP" if is_tcp else "Portal TSJ"
                portal_url = "https://jurisprudencia.tcpbolivia.bo" if is_tcp else "https://jurisprudencia.tsj.bo"
                id_tag = f" *(ID {'TCP' if is_tcp else 'TSJ'}: #{vc['id_origen']})*" if vc.get("id_origen") else ""
                link_md = f"[{vc['cita']}]({link})" if link else vc["cita"]
                final_output += f"- ✅ {link_md}{id_tag} — [{portal_name}]({portal_url})\n"
    else:
        final_output += "- *No se requirieron o no se citaron números específicos de resoluciones.*\n"

    if leyes_results:
        normas_validas = []
        seen_urls = set()
        for lr in leyes_results:
            url = lr.get("url", "")
            title = lr.get("titulo", "").strip()
            # Limpiar títulos largos o con saltos de línea producidos por snippets
            if "\n" in title:
                title = title.split("\n")[0].strip()

            # Limpiar concatenaciones generadas por buscadores (ej: "Bolivia: Código...Bolivia: Decreto...")
            title = re.sub(r'(?i)(\.\.\.|\s*-?\s*)\s*Bolivia:.*$', '', title).strip()

            if (
                url
                and url not in seen_urls
                and "lexivox.org/norms/" in url
                and not lr.get("error")
                and not title.startswith("Búsqueda para:")
                and not title.startswith("Buscar normas")
            ):
                seen_urls.add(url)
                normas_validas.append(f"- 📜 [{title}]({url})")

        if normas_validas:
            final_output += "\n**Normativa Oficial Consultada:**\n" + "\n".join(normas_validas) + "\n"

    if unique_hallucinated:
        final_output += f"\n> ⚠️ **Advertencia de Grounding:** Se detectaron citas no contrastadas en el corpus: {', '.join(unique_hallucinated)}.\n"

    return {
        "grounding_passed": grounding_passed,
        "verified_citations": verified_citations,
        "final_answer": final_output,
        "messages": [AIMessage(content=final_output)]
    }

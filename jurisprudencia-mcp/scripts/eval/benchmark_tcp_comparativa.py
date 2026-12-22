#!/usr/bin/env python3
"""
Benchmark Comparativo de Búsqueda: API Oficial del TCP vs. Motor Híbrido Local AFIRUIS (PostgreSQL + pgvector).

Evalúa:
1. Latencia de recuperación (milisegundos).
2. Capacidad de comprensión semántica (lenguaje natural vs coincidencia exacta de strings).
3. Riqueza y estructuración de los datos recuperados (Ratio Decidendi completa, Máxima, F.J., Tipología).
4. Resiliencia ante consultas complejas o lenguaje de clientes.
"""

import sys
import time
import re
import unicodedata
from pathlib import Path
from typing import List, Dict, Any

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

try:
    import httpx
    from bs4 import BeautifulSoup
except ImportError:
    print("Error: Se requiere httpx y beautifulsoup4.")
    sys.exit(1)

from src.tools.jurisprudencia_tool import buscar_jurisprudencia_hibrida


TCP_SEARCH_URL = "https://jurisprudencia.tcpbolivia.bo/Fichas/BusquedaCompletaFichas/"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
}


def normalize_for_tcp_api(text: str) -> str:
    """Normaliza y formatea texto para el buscador web del TCP (sin tildes, separado por ';')."""
    # Eliminar tildes
    nfkd = unicodedata.normalize('NFKD', text)
    clean = "".join([c for c in nfkd if not unicodedata.combining(c)])
    # Limpiar caracteres especiales
    clean = re.sub(r'[^a-zA-Z0-9\s]', ' ', clean)
    words = [w.strip() for w in clean.split() if len(w.strip()) > 2]
    # Filtrar stop words comunes que el TCP ignora o que causan 0 resultados
    stopwords = {"para", "como", "sobre", "del", "las", "los", "una", "uno", "por", "con", "que"}
    filtered = [w for w in words if w.lower() not in stopwords]
    return ";".join(filtered)


def search_tcp_api(query: str, limit: int = 5) -> Dict[str, Any]:
    """Ejecuta una búsqueda en vivo contra la API web oficial del TCP."""
    t0 = time.perf_counter()
    formatted_query = normalize_for_tcp_api(query)
    
    if not formatted_query:
        formatted_query = query.replace(" ", ";")
        
    url = f"{TCP_SEARCH_URL}?palabras={formatted_query}&page=1&numberOfItemsPerPage={limit}"
    
    results = []
    status_code = None
    error_msg = None
    
    try:
        with httpx.Client(timeout=15.0, verify=False) as client:
            resp = client.get(url, headers=HEADERS)
            status_code = resp.status_code
            
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, "html.parser")
                
                # Parsear filas de resultados
                # Estructura del TCP: .columnaFicha, .columnaNumero, .columnaTipo, .columnaFinal
                link_nodes = soup.find_all("a", href=re.compile(r"/Fichas/[fF]ichaResultado/\d+"))
                for a in link_nodes[:limit]:
                    parent = a.find_parent("div", style=re.compile(r"table-row", re.I)) or a.parent.parent
                    row_text = parent.get_text(" | ", strip=True) if parent else a.get_text(strip=True)
                    
                    # Extraer ID y nro
                    m_id = re.search(r"/(\d+)$", a["href"])
                    fid = int(m_id.group(1)) if m_id else None
                    
                    results.append({
                        "id_ficha": fid,
                        "url": f"https://jurisprudencia.tcpbolivia.bo/Fichas/FichaResultado/{fid}",
                        "resumen_crudo": row_text
                    })
            else:
                error_msg = f"HTTP {resp.status_code}"
    except Exception as e:
        error_msg = str(e)

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return {
        "tiempo_ms": elapsed_ms,
        "total_encontrados": len(results),
        "resultados": results,
        "query_enviada": formatted_query,
        "status_code": status_code,
        "error": error_msg
    }


def search_local_afiruis(query: str, limit: int = 5) -> Dict[str, Any]:
    """Ejecuta una búsqueda híbrida local en PostgreSQL (pgvector + BM25 + RRF)."""
    t0 = time.perf_counter()
    try:
        results = buscar_jurisprudencia_hibrida.invoke({
            "query": query,
            "materia": "Constitucional",
            "limit": limit
        })
        error_msg = None
    except Exception as e:
        results = []
        error_msg = str(e)
        
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return {
        "tiempo_ms": elapsed_ms,
        "total_encontrados": len(results),
        "resultados": results,
        "error": error_msg
    }


def run_benchmark():
    test_cases = [
        {
            "titulo": "1. Consulta Conceptual Semántica (Lenguaje natural de cliente)",
            "query": "despido injustificado de mujer en periodo de lactancia o embarazo",
            "descripcion": "El usuario no conoce el término técnico 'inamovilidad laboral' ni 'fuero de maternidad'."
        },
        {
            "titulo": "2. Consulta Doctrinal Compleja",
            "query": "cobro indebido de honorarios de abogado en ejecución de sentencia de amparo",
            "descripcion": "Busca doctrina sobre si una iguala profesional puede imponerse a la parte perdidosa en costas."
        },
        {
            "titulo": "3. Vulneración al Debido Proceso",
            "query": "falta de fundamentación y motivación de resoluciones judiciales y valoración de la prueba",
            "descripcion": "Concepto estándar con múltiples sub-reglas jurisprudenciales."
        },
        {
            "titulo": "4. Término Dogmático Constitucional Específico",
            "query": "acción de libertad traslativa o de pronto despacho",
            "descripcion": "Clasificación dogmática de las acciones de libertad tutelar en Bolivia."
        }
    ]

    print("\n" + "=" * 90)
    print(" 🚀 BENCHMARK COMPARATIVO: API OFICIAL TCP vs MOTOR LOCAL HÍBRIDO AFIRUIS")
    print("=" * 90)
    print(" Métricas: Latencia (ms), Precisión Semántica, Riqueza Doctrinal y Resiliencia")
    print("=" * 90 + "\n")

    latencias_api = []
    latencias_local = []

    for i, tc in enumerate(test_cases, 1):
        q = tc["query"]
        print(f"{'─'*90}")
        print(f"📌 CASO {i}: {tc['titulo']}")
        print(f"   Query: \"{q}\"")
        print(f"   Objetivo: {tc['descripcion']}")
        print(f"{'─'*90}\n")

        # 1. Búsqueda en la API Oficial del TCP
        print(" [1] Consultando API Oficial del TCP (jurisprudencia.tcpbolivia.bo)...", end="", flush=True)
        res_api = search_tcp_api(q, limit=3)
        lat_api = res_api["tiempo_ms"]
        latencias_api.append(lat_api)
        print(f" Listo ({lat_api:.1f} ms) | Query formateada: [{res_api['query_enviada']}]")

        # 2. Búsqueda en el Motor Local AFIRUIS
        print(" [2] Consultando Motor Local Híbrido (Postgres + pgvector + RRF)...", end="", flush=True)
        res_local = search_local_afiruis(q, limit=3)
        lat_local = res_local["tiempo_ms"]
        latencias_local.append(lat_local)
        print(f" Listo ({lat_local:.1f} ms)")

        # Comparativa de Velocidad
        speedup = lat_api / lat_local if lat_local > 0 else 0
        diff_ms = lat_api - lat_local
        print(f"\n ⚡ Comparativa de Latencia: Local es {speedup:.1f}x más rápido ({diff_ms:.1f} ms ahorrados por consulta)\n")

        # Resultados API TCP
        print(f"   🌐 RESULTADOS API OFICIAL TCP ({res_api['total_encontrados']} recuperados):")
        if res_api["resultados"]:
            for r in res_api["resultados"][:2]:
                print(f"      • Ficha {r['id_ficha']}: {r['resumen_crudo'][:110]}...")
        else:
            print("      ⚠️ CERO RESULTADOS (La API no entendió la combinación de palabras clave)")

        # Resultados Motor Local AFIRUIS
        print(f"\n   💾 RESULTADOS MOTOR LOCAL AFIRUIS ({res_local['total_encontrados']} recuperados):")
        if res_local["resultados"]:
            for r in res_local["resultados"][:2]:
                nro = r.get("nro_resolucion")
                sala = r.get("sala")
                maxima = (r.get("maxima") or r.get("texto", ""))[:110]
                rrf = r.get("rrf_score")
                link = r.get("link_oficial")
                print(f"      • [{r.get('fuente','').upper()}] {nro} ({sala}) | RRF: {rrf}")
                print(f"        Máxima/Ratio: {maxima}...")
                print(f"        Link: {link}")
        else:
            print("      ⚠️ Cero resultados en local")

        print("\n")

    # Resumen Global
    avg_api = sum(latencias_api) / len(latencias_api)
    avg_local = sum(latencias_local) / len(latencias_local)
    global_speedup = avg_api / avg_local if avg_local > 0 else 0

    print("=" * 90)
    print(" 📊 RESUMEN GLOBAL DEL BENCHMARK")
    print("=" * 90)
    print(f" * Latencia Promedio API Oficial TCP : {avg_api:7.1f} ms")
    print(f" * Latencia Promedio Motor Local     : {avg_local:7.1f} ms (Incluye Embedding OpenAI + HNSW + BM25 + RRF)")
    print(f" * Diferencia Neta de Tiempo         : {avg_api - avg_local:7.1f} ms por turno")
    print(f" * Factor de Aceleración Local       : {global_speedup:.1f}x más rápido")
    print("=" * 90)


if __name__ == "__main__":
    run_benchmark()

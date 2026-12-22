#!/usr/bin/env python3
"""
Script de descarga masiva y extracción estructurada de jurisprudencias del Tribunal Constitucional Plurinacional (TCP Bolivia).

Portal objetivo: https://jurisprudencia.tcpbolivia.bo/

Características y Optimizaciones:
1. Arquitectura Asíncrona con Worker Pool (Queue O(1)): Permite alta concurrencia controlada sin saturar memoria ni CPU.
2. Pre-escaneo ultra rápido en RAM con os.scandir(): Detecta archivos existentes para reanudar descargas interrumpidas de forma instantánea.
3. Parser Robusto con BeautifulSoup4: Extrae metadatos y todas las secciones doctrinales (Titulación, Problema Jurídico, Ratio Decidendi, Precedente, Línea Jurisprudencial, Jurisprudencia Indicativa, etc.).
4. Escritura Atómica I/O no bloqueante: Utiliza archivos temporales y asyncio.to_thread para evitar bloqueos del event loop.
5. Soporte para Enlaces PDF Oficiales: Asigna la URL directa a la descarga de la resolución completa.
"""

import argparse
import asyncio
import json
import logging
import os
import re
import signal
import sys
import time
from pathlib import Path
from typing import Set, Dict, Any, Optional

try:
    import httpx
except ImportError:
    print("Error: Se requiere 'httpx'. Instálalo con: pip install httpx")
    sys.exit(1)

try:
    from bs4 import BeautifulSoup
except ImportError:
    print("Error: Se requiere 'beautifulsoup4'. Instálalo con: pip install beautifulsoup4")
    sys.exit(1)

try:
    from tqdm import tqdm
except ImportError:
    tqdm = None


BASE_URL = "https://jurisprudencia.tcpbolivia.bo"
FICHA_URL_TEMPLATE = f"{BASE_URL}/Fichas/FichaResultado/{{}}"
PDF_URL_TEMPLATE = f"{BASE_URL}/Fichas/ObtieneResolucion?idFicha={{}}"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
}


def scan_existing_ids(output_dir: Path) -> Set[int]:
    """
    Escanea la carpeta de destino una sola vez al inicio usando os.scandir.
    Retorna un set con los IDs ya descargados válidos.
    """
    existing_ids = set()
    if not output_dir.exists():
        return existing_ids

    pattern = re.compile(r"^tcp_ficha_(\d+)\.json$")
    try:
        with os.scandir(output_dir) as entries:
            for entry in entries:
                if entry.is_file():
                    match = pattern.match(entry.name)
                    if match:
                        try:
                            if entry.stat().st_size > 50:  # Archivo no vacío ni corrupto
                                existing_ids.add(int(match.group(1)))
                        except OSError:
                            pass
    except Exception as e:
        print(f"Advertencia al escanear directorio: {e}")

    return existing_ids


def parse_tcp_html(html_text: str, ficha_id: int) -> Optional[Dict[str, Any]]:
    """
    Parsea el documento HTML de una ficha del TCP y extrae los campos estructurados.
    Retorna None si la página corresponde a un error, página vacía o no encontrada.
    """
    if not html_text or len(html_text) < 1000:
        return None

    if "Ocurrió un error" in html_text or "No se encuentra" in html_text or ("Iniciar Sesión" in html_text and "Ficha Jurisprudencial" not in html_text):
        return None

    soup = BeautifulSoup(html_text, "html.parser")

    # 1. Extraer título / número de resolución
    title_el = soup.find("h1") or soup.find("h2") or soup.find("h3")
    nro_resolucion = ""
    if title_el:
        raw_title = title_el.get_text(strip=True)
        # Limpieza de prefijo "Ficha Jurisprudencial:"
        m = re.search(r"(?:Ficha\s+Jurisprudencial:\s*)?([A-Z]{1,4}\s*[\d\w\-\/]+)", raw_title, re.IGNORECASE)
        if m:
            nro_resolucion = m.group(1).strip()
        else:
            nro_resolucion = raw_title.replace("Ficha Jurisprudencial:", "").strip()

    # Si no tiene número de resolución válido, no es una ficha utilizable
    if not nro_resolucion:
        return None

    # Extraer gestión / año de la resolución (ej. SCP 0001/2019-CDP -> 2019)
    gestion = None
    m_year = re.search(r"/(\d{4})", nro_resolucion)
    if m_year:
        gestion = int(m_year.group(1))

    # 2. Extraer tabla de metadatos (Tipo de Jurisprudencia, Tipo de Resolución)
    metadata = {}
    for tr in soup.find_all("tr"):
        cells = tr.find_all(["th", "td"])
        if len(cells) >= 2:
            key = cells[0].get_text(strip=True).replace(":", "")
            val = cells[1].get_text(strip=True)
            if key and val:
                metadata[key] = val

    tipo_jurisprudencia = metadata.get("Tipo de Jurisprudencia", "")
    tipo_resolucion = metadata.get("Tipo de Resolución", "")

    # 3. Extraer pestañas doctrinales
    def get_tab_text(tab_id: str) -> str:
        div = soup.find("div", id=tab_id)
        if not div:
            return ""
        text = div.get_text(separator="\n", strip=True)
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        return "\n\n".join(lines)

    titulacion = get_tab_text("tabs-Extracto")
    problema_juridico = get_tab_text("tabs-ProblemaJuridico")
    contextualizacion_linea = get_tab_text("tabs-Contextualizacion")
    precedente_resolucion = get_tab_text("tabs-PrecedenteResolucion")
    sintesis_ratio = get_tab_text("tabs-Sintesis") or get_tab_text("tabs-SintesisRatio")
    ratio_decidendi = get_tab_text("tabs-RatioDecidendi")
    jurisprudencia_indicativa = get_tab_text("tabs-JurisprudenciaIndicativa")
    estandar_mas_alto = get_tab_text("tabs-PrecedenteTexto")
    voto_disidente = get_tab_text("tabs-VotoDisidente")
    palabras_clave = get_tab_text("tabs-PalabrasClave")

    # 4. Extraer IDs de ramas temáticas
    input_ramas = soup.find("input", id="IdRamas")
    ramas_ids = input_ramas.get("value", "").strip() if input_ramas else ""

    # Comprobación de contenido sustancial: al menos un campo doctrinal debe contener texto
    doctrinal_fields = [
        titulacion, problema_juridico, contextualizacion_linea,
        precedente_resolucion, sintesis_ratio, ratio_decidendi,
        jurisprudencia_indicativa, estandar_mas_alto
    ]
    if not any(field.strip() for field in doctrinal_fields):
        return None

    # Construir objeto estructurado completo
    structured_data = {
        "id_ficha": ficha_id,
        "nro_resolucion": nro_resolucion,
        "gestion": gestion,
        "tipo_jurisprudencia": tipo_jurisprudencia,
        "tipo_resolucion": tipo_resolucion,
        "titulacion": titulacion,
        "problema_juridico": problema_juridico,
        "contextualizacion_linea": contextualizacion_linea,
        "precedente_resolucion": precedente_resolucion,
        "sintesis_ratio": sintesis_ratio,
        "ratio_decidendi": ratio_decidendi,
        "jurisprudencia_indicativa": jurisprudencia_indicativa,
        "estandar_mas_alto": estandar_mas_alto,
        "voto_disidente": voto_disidente,
        "palabras_clave": palabras_clave,
        "ramas_ids": ramas_ids,
        "url_ficha": FICHA_URL_TEMPLATE.format(ficha_id),
        "url_pdf": PDF_URL_TEMPLATE.format(ficha_id),
        "fuente": "Tribunal Constitucional Plurinacional (TCP Bolivia)"
    }

    return structured_data


def save_json_file(target_file: Path, data: dict):
    """Guarda el archivo JSON de forma atómica en disco."""
    temp_file = target_file.with_name(f".{target_file.name}.tmp")
    try:
        with open(temp_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        temp_file.replace(target_file)
    except Exception as e:
        if temp_file.exists():
            try:
                temp_file.unlink()
            except OSError:
                pass
        raise e


class TCPJurisprudenciaDownloader:
    def __init__(
        self,
        output_dir: Path,
        start_id: int = 1,
        end_id: int = 66000,
        concurrency: int = 10,
        timeout: float = 15.0,
        max_retries: int = 3,
        log_file: str = "descarga_tcp.log",
        sleep_between_req: float = 0.0,
        no_bar: bool = False
    ):
        self.output_dir = output_dir
        self.start_id = start_id
        self.end_id = end_id
        self.concurrency = concurrency
        self.timeout = timeout
        self.max_retries = max_retries
        self.log_file = log_file
        self.sleep_between_req = sleep_between_req
        self.no_bar = no_bar

        self.output_dir.mkdir(parents=True, exist_ok=True)
        self._setup_logging()

        self.existing_ids: Set[int] = set()
        self.stats = {
            "total_ids": (end_id - start_id + 1),
            "omitted_existing": 0,
            "downloaded_ok": 0,
            "not_found": 0,
            "errors": 0,
            "start_time": 0.0,
            "end_time": 0.0,
        }
        self.stop_event = asyncio.Event()

    def _setup_logging(self):
        """Configura el archivo de log."""
        self.logger = logging.getLogger("TCPDownloader")
        self.logger.setLevel(logging.INFO)
        self.logger.handlers = []

        file_handler = logging.FileHandler(self.log_file, encoding="utf-8")
        file_formatter = logging.Formatter(
            "%(asctime)s [%(levelname)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        file_handler.setFormatter(file_formatter)
        self.logger.addHandler(file_handler)

    async def _worker(
        self,
        worker_id: int,
        queue: asyncio.Queue,
        client: httpx.AsyncClient,
        pbar: Optional[Any]
    ):
        """Worker asíncrono para consumir IDs de la cola."""
        while not self.stop_event.is_set():
            try:
                fid = queue.get_nowait()
            except asyncio.QueueEmpty:
                break

            try:
                await self._process_single_id(client, fid)
            except Exception as e:
                self.logger.error(f"Worker {worker_id} - Error no controlado con ID {fid}: {e}")
                self.stats["errors"] += 1
            finally:
                if pbar:
                    pbar.update(1)
                queue.task_done()

            if self.sleep_between_req > 0:
                await asyncio.sleep(self.sleep_between_req)

    async def _process_single_id(self, client: httpx.AsyncClient, fid: int):
        """Descarga y parsea una ficha individual del TCP."""
        if fid in self.existing_ids:
            self.stats["omitted_existing"] += 1
            return

        url = FICHA_URL_TEMPLATE.format(fid)
        target_file = self.output_dir / f"tcp_ficha_{fid}.json"

        for attempt in range(1, self.max_retries + 1):
            if self.stop_event.is_set():
                return

            try:
                resp = await client.get(url, timeout=self.timeout)

                if resp.status_code == 200:
                    parsed_data = parse_tcp_html(resp.text, fid)
                    if parsed_data:
                        await asyncio.to_thread(save_json_file, target_file, parsed_data)
                        self.existing_ids.add(fid)
                        self.stats["downloaded_ok"] += 1
                        self.logger.info(f"ID {fid}: OK - {parsed_data.get('nro_resolucion')} ({parsed_data.get('tipo_resolucion')})")
                        return
                    else:
                        self.stats["not_found"] += 1
                        self.logger.info(f"ID {fid}: Ficha vacía o sin contenido doctrinal")
                        return

                elif resp.status_code == 404:
                    self.stats["not_found"] += 1
                    self.logger.info(f"ID {fid}: HTTP 404")
                    return

                elif resp.status_code == 500:
                    # En el TCP, el servidor retorna 500 cuando el ID de ficha no existe en su base de datos
                    self.stats["not_found"] += 1
                    self.logger.info(f"ID {fid}: No existe (HTTP 500)")
                    return

                elif resp.status_code in (429, 502, 503, 504):
                    wait = attempt * 2.0
                    self.logger.warning(f"ID {fid}: HTTP {resp.status_code} (Reintento {attempt}/{self.max_retries}). Esperando {wait}s...")
                    await asyncio.sleep(wait)
                else:
                    self.logger.warning(f"ID {fid}: HTTP inesperado {resp.status_code}")

            except (httpx.RequestError, httpx.TimeoutException) as e:
                wait = attempt * 1.5
                self.logger.warning(f"ID {fid}: Error de red/timeout ({type(e).__name__}). Reintento {attempt}/{self.max_retries} en {wait}s...")
                await asyncio.sleep(wait)
            except Exception as e:
                self.logger.error(f"ID {fid}: Error inesperado: {e}")
                break

        self.stats["errors"] += 1
        self.logger.error(f"ID {fid}: Falló tras {self.max_retries} intentos.")

    async def run(self):
        """Inicia el pipeline de extracción concurrente."""
        self.stats["start_time"] = time.time()

        print("\n" + "=" * 75)
        print(" EXTRACTOR MASIVO DE JURISPRUDENCIA - TRIBUNAL CONSTITUCIONAL (TCP BOLIVIA)")
        print("=" * 75)
        print(f" * Rango de IDs        : {self.start_id} -> {self.end_id}")
        print(f" * Concurrencia        : {self.concurrency} workers asíncronos")
        print(f" * Carpeta destino     : {self.output_dir.resolve()}")
        print(f" * Archivo de log      : {Path(self.log_file).resolve()}")
        print("-" * 75)

        print(" * Escaneando archivos existentes en disco...", end="", flush=True)
        t0 = time.time()
        self.existing_ids = await asyncio.to_thread(scan_existing_ids, self.output_dir)
        t_scan = time.time() - t0
        print(f" Listo ({len(self.existing_ids)} fichas ya descargadas en {t_scan:.2f}s)")
        print("=" * 75 + "\n")

        queue = asyncio.Queue()
        for fid in range(self.start_id, self.end_id + 1):
            queue.put_nowait(fid)

        limits = httpx.Limits(
            max_keepalive_connections=self.concurrency,
            max_connections=self.concurrency * 2
        )

        async with httpx.AsyncClient(
            headers=HEADERS,
            limits=limits,
            verify=False,
            follow_redirects=True
        ) as client:
            pbar = None
            if not self.no_bar and tqdm is not None:
                pbar = tqdm(
                    total=self.stats["total_ids"],
                    desc="Descargando Fichas TCP",
                    unit="fichas",
                    dynamic_ncols=True,
                    bar_format="{l_bar}{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}, {rate_fmt}]"
                )

            workers = [
                asyncio.create_task(self._worker(i, queue, client, pbar))
                for i in range(self.concurrency)
            ]

            def signal_handler():
                print("\n[!] Interrupción solicitada. Finalizando tareas pendientes...")
                self.stop_event.set()

            loop = asyncio.get_running_loop()
            if sys.platform != "win32":
                for sig in (signal.SIGINT, signal.SIGTERM):
                    loop.add_signal_handler(sig, signal_handler)

            try:
                await asyncio.gather(*workers)
            except KeyboardInterrupt:
                signal_handler()
                await asyncio.gather(*workers, return_exceptions=True)
            finally:
                if pbar:
                    pbar.close()

        self.stats["end_time"] = time.time()
        self._print_summary()

    def _print_summary(self):
        """Imprime el resumen de la sesión."""
        duration = self.stats["end_time"] - self.stats["start_time"]
        total_p = self.stats["total_ids"]
        tasa = total_p / duration if duration > 0 else 0

        print("\n" + "=" * 75)
        print(" RESUMEN DE LA EXTRACCIÓN TCP")
        print("=" * 75)
        print(f" Total IDs consultados     : {total_p:,}")
        print(f" Fichas descargadas (OK)   : {self.stats['downloaded_ok']:,}")
        print(f" Omitidas (ya existían)    : {self.stats['omitted_existing']:,}")
        print(f" No encontradas / vacías   : {self.stats['not_found']:,}")
        print(f" Errores de descarga       : {self.stats['errors']:,}")
        print(f" Tiempo transcurrido       : {duration:.2f} s ({duration/60:.2f} min)")
        print(f" Velocidad promedio        : {tasa:.2f} IDs/s")
        print("=" * 75)


def parse_arguments():
    parser = argparse.ArgumentParser(
        description="Extractor asíncrono y masivo de jurisprudencia del TCP Bolivia."
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="data/tcp_fichas",
        help="Directorio donde se guardarán los archivos JSON (defecto: data/tcp_fichas)"
    )
    parser.add_argument(
        "--start-id",
        type=int,
        default=1,
        help="ID inicial de ficha a descargar (defecto: 1)"
    )
    parser.add_argument(
        "--end-id",
        type=int,
        default=66000,
        help="ID final de ficha a descargar (defecto: 66000)"
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=10,
        help="Número de workers asíncronos concurrentes (defecto: 10)"
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=15.0,
        help="Timeout en segundos para cada petición HTTP (defecto: 15.0)"
    )
    parser.add_argument(
        "--max-retries",
        type=int,
        default=3,
        help="Reintentos automáticos por ID en caso de fallo (defecto: 3)"
    )
    parser.add_argument(
        "--sleep",
        type=float,
        default=0.0,
        help="Tiempo de espera en segundos entre peticiones por worker (defecto: 0.0)"
    )
    parser.add_argument(
        "--log-file",
        type=str,
        default="descarga_tcp.log",
        help="Ruta del archivo de registro (defecto: descarga_tcp.log)"
    )
    parser.add_argument(
        "--no-bar",
        action="store_true",
        help="Desactiva la barra de progreso tqdm"
    )
    return parser.parse_args()


def main():
    args = parse_arguments()
    output_path = Path(args.output_dir)

    downloader = TCPJurisprudenciaDownloader(
        output_dir=output_path,
        start_id=args.start_id,
        end_id=args.end_id,
        concurrency=args.concurrency,
        timeout=args.timeout,
        max_retries=args.max_retries,
        log_file=args.log_file,
        sleep_between_req=args.sleep,
        no_bar=args.no_bar
    )

    try:
        asyncio.run(downloader.run())
    except KeyboardInterrupt:
        print("\n[!] Proceso detenido por el usuario.")
        sys.exit(0)


if __name__ == "__main__":
    main()

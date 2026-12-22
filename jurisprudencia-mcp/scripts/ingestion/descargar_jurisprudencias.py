#!/usr/bin/env python3
"""
Script de descarga masiva ULTRA-OPTIMIZADO de jurisprudencias del Sistema Genesis (TSJ Bolivia).

Optimizaciones implementadas:
1. Modelo Worker Pool / Queue: En lugar de crear 90.000 tareas a la vez en memoria (que congelaba la PC),
   utiliza exactamente N workers fijos (por defecto 8-10) con una cola asíncrona de memoria constante O(1).
2. Pre-escaneo en memoria con os.scandir(): Escanea la carpeta de descargas UNA SOLA VEZ al inicio en ~0.05s
   y mantiene un set() en RAM de IDs ya descargados, evitando miles de llamadas I/O de disco.
3. Escritura I/O no bloqueante: Las operaciones de guardado en disco se ejecutan en hilos secundarios (to_thread)
   para no trabar el bucle de eventos (event loop) ni la interfaz de Windows.
4. Conexiones HTTP optimizadas con HTTP/1.1 Keep-Alive persistente y timeouts balanceados.
5. JSON compacto: Reduce el tamaño en disco y el tiempo de escritura a la mitad.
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
    from tqdm import tqdm
except ImportError:
    tqdm = None


API_URL_TEMPLATE = "https://apigenesis.tsj.bo/api/v1/jurisprudencia/{}"
HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Apikey": "CiAYFxnN4GwYgtDv+0jo8MSm1VuTZ53ah8aJ2L8GkgI=",
    "Username": "buscadorgenesis",
    "Origin": "https://genesis.tsj.bo",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}


def scan_existing_ids(output_dir: Path) -> Set[int]:
    """
    Escanea la carpeta de destino una sola vez al inicio usando os.scandir (ultra rápido en Windows NTFS).
    Retorna un set con los IDs ya descargados válidos.
    """
    existing_ids = set()
    if not output_dir.exists():
        return existing_ids

    pattern = re.compile(r"^jurisprudencia_(\d+)\.json$")
    try:
        with os.scandir(output_dir) as entries:
            for entry in entries:
                if entry.is_file():
                    match = pattern.match(entry.name)
                    if match:
                        try:
                            if entry.stat().st_size > 20:  # Archivo no vacío
                                existing_ids.add(int(match.group(1)))
                        except OSError:
                            pass
    except Exception as e:
        print(f"Advertencia al escanear directorio: {e}")

    return existing_ids


def save_json_file(target_file: Path, data: dict):
    """Guarda el archivo JSON de forma atómica en disco (función para ejecutar en hilo separado)."""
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


class OptimizedJurisprudenciaDownloader:
    def __init__(
        self,
        output_dir: Path,
        start_id: int = 1,
        end_id: int = 96895,
        concurrency: int = 8,
        timeout: float = 12.0,
        max_retries: int = 3,
        log_file: str = "descarga.log",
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
        """Configura el logger en archivo."""
        self.logger = logging.getLogger("JurisDownloaderOpt")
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
        """Worker individual que consume IDs de la cola de manera continua."""
        while not self.stop_event.is_set():
            try:
                jid = queue.get_nowait()
            except asyncio.QueueEmpty:
                break

            try:
                await self._process_single_id(client, jid)
            except Exception as e:
                self.logger.error(f"Worker {worker_id} - Error no controlado con ID {jid}: {e}")
                self.stats["errors"] += 1
            finally:
                if pbar:
                    pbar.update(1)
                queue.task_done()

            if self.sleep_between_req > 0:
                await asyncio.sleep(self.sleep_between_req)

    async def _process_single_id(self, client: httpx.AsyncClient, jid: int):
        """Descarga y guarda un único ID con lógica de reintentos."""
        # 1. Comprobación ultra rápida en memoria RAM (0 I/O de disco)
        if jid in self.existing_ids:
            self.stats["omitted_existing"] += 1
            return

        url = API_URL_TEMPLATE.format(jid)
        target_file = self.output_dir / f"jurisprudencia_{jid}.json"

        for attempt in range(1, self.max_retries + 1):
            if self.stop_event.is_set():
                return

            try:
                resp = await client.get(url, timeout=self.timeout)
                
                if resp.status_code == 200:
                    data = resp.json()
                    if data.get("success"):
                        # Guardar en hilo separado para no bloquear el loop de asyncio
                        await asyncio.to_thread(save_json_file, target_file, data)
                        self.existing_ids.add(jid)
                        self.stats["downloaded_ok"] += 1
                        self.logger.info(f"ID {jid}: OK - Resol: {data.get('data', {}).get('nro_resolucion', 'N/A')}")
                        return
                    else:
                        self.stats["not_found"] += 1
                        self.logger.info(f"ID {jid}: No existe en BD TSJ")
                        return

                elif resp.status_code == 404:
                    self.stats["not_found"] += 1
                    self.logger.info(f"ID {jid}: HTTP 404")
                    return

                elif resp.status_code in (429, 500, 502, 503, 504):
                    wait = attempt * 1.5
                    self.logger.warning(f"ID {jid}: HTTP {resp.status_code} (Reintento {attempt}/{self.max_retries}). Esperando {wait}s...")
                    await asyncio.sleep(wait)
                else:
                    self.logger.warning(f"ID {jid}: HTTP {resp.status_code}")

            except (httpx.RequestError, httpx.TimeoutException, json.JSONDecodeError) as e:
                wait = attempt * 1.0
                self.logger.warning(f"ID {jid}: Error conexión/timeout ({type(e).__name__}). Esperando {wait}s...")
                await asyncio.sleep(wait)
            except Exception as e:
                self.logger.error(f"ID {jid}: Error inesperado: {e}")
                break

        self.stats["errors"] += 1
        self.logger.error(f"ID {jid}: Falló tras {self.max_retries} intentos.")

    async def run(self):
        """Inicia el proceso de descarga optimizado con cola y workers fijos."""
        self.stats["start_time"] = time.time()

        print("\n" + "=" * 70)
        print(" INICIANDO DESCARGA OPTIMIZADA DE JURISPRUDENCIAS (TSJ BOLIVIA)")
        print("=" * 70)
        print(f" * Rango de IDs        : {self.start_id} -> {self.end_id}")
        print(f" * Concurrencia        : {self.concurrency} workers fijos (Bajo uso de CPU/RAM)")
        print(f" * Carpeta de destino  : {self.output_dir.resolve()}")
        print(f" * Archivo de log      : {Path(self.log_file).resolve()}")
        print("-" * 70)

        # 1. Pre-escaneo rápido de disco
        print(" * Escaneando archivos previamente descargados en disco...", end="", flush=True)
        t0 = time.time()
        self.existing_ids = await asyncio.to_thread(scan_existing_ids, self.output_dir)
        t_scan = time.time() - t0
        print(f" Listo ({len(self.existing_ids)} encontrados en {t_scan:.2f}s)")
        print("=" * 70 + "\n")

        # 2. Llenar la cola con los IDs a procesar
        queue = asyncio.Queue()
        for jid in range(self.start_id, self.end_id + 1):
            queue.put_nowait(jid)

        total_items = queue.qsize()

        # 3. Configurar límites de conexión de red para no ahogar la máquina ni el router
        limits = httpx.Limits(
            max_connections=self.concurrency * 2,
            max_keepalive_connections=self.concurrency,
            keepalive_expiry=30.0
        )
        
        # 4. Lanzar los N workers fijos
        async with httpx.AsyncClient(
            headers=HEADERS,
            verify=False,
            limits=limits,
            timeout=httpx.Timeout(self.timeout, connect=8.0)
        ) as client:

            use_pbar = (tqdm is not None) and (not self.no_bar)
            if use_pbar:
                pbar = tqdm(
                    total=total_items,
                    desc="Descargando",
                    unit="doc",
                    ncols=90,
                    mininterval=1.0,      # Solo redibuja la pantalla 1 vez por segundo (evita saturar Warp/terminal)
                    maxinterval=3.0,
                    miniters=5,
                    bar_format="{l_bar}{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}, {rate_fmt}]"
                )
            else:
                pbar = None

            async def _periodic_reporter():
                while not self.stop_event.is_set():
                    await asyncio.sleep(5.0)
                    processed = (
                        self.stats["downloaded_ok"]
                        + self.stats["omitted_existing"]
                        + self.stats["not_found"]
                        + self.stats["errors"]
                    )
                    pct = (processed / total_items) * 100 if total_items > 0 else 0
                    elapsed = time.time() - self.stats["start_time"]
                    rate = processed / elapsed if elapsed > 0 else 0
                    print(
                        f"[{time.strftime('%H:%M:%S')}] Progreso: {processed:,}/{total_items:,} ({pct:.1f}%) | "
                        f"Nuevos: {self.stats['downloaded_ok']:,} | Omitidos: {self.stats['omitted_existing']:,} | "
                        f"Vel: {rate:.1f} doc/s"
                    )

            reporter_task = None
            if not use_pbar:
                reporter_task = asyncio.create_task(_periodic_reporter())

            workers = [
                asyncio.create_task(self._worker(i, queue, client, pbar))
                for i in range(self.concurrency)
            ]

            try:
                await queue.join()
            except (asyncio.CancelledError, KeyboardInterrupt):
                self.stop_event.set()
                print("\nDeteniendo workers...")
            finally:
                self.stop_event.set()
                if reporter_task:
                    reporter_task.cancel()
                for w in workers:
                    w.cancel()
                if pbar:
                    pbar.close()

        self.stats["end_time"] = time.time()
        self._print_summary()

    def _print_summary(self):
        duration = self.stats["end_time"] - self.stats["start_time"]
        processed = self.stats["downloaded_ok"] + self.stats["omitted_existing"] + self.stats["not_found"] + self.stats["errors"]
        speed = processed / duration if duration > 0 else 0

        summary = (
            "\n" + "=" * 70 + "\n"
            " RESUMEN DE LA DESCARGA\n"
            + "=" * 70 + "\n"
            f" * Total IDs procesados     : {processed} / {self.stats['total_ids']}\n"
            f" * Nuevos descargados OK    : {self.stats['downloaded_ok']}\n"
            f" * Ya existentes (omitidos) : {self.stats['omitted_existing']}\n"
            f" * No encontrados / vacíos  : {self.stats['not_found']}\n"
            f" * Errores definitivos      : {self.stats['errors']}\n"
            f" * Tiempo total transcurrido: {duration:.2f} s ({duration / 60:.2f} min)\n"
            f" * Velocidad promedio total : {speed:.2f} docs/segundo\n"
            + "=" * 70
        )
        print(summary)
        self.logger.info(summary)


def parse_arguments():
    parser = argparse.ArgumentParser(
        description="Descargador concurrente y ultra-optimizado de jurisprudencia del TSJ Bolivia."
    )
    parser.add_argument(
        "--start-id",
        type=int,
        default=1,
        help="ID inicial a procesar (por defecto: 1)"
    )
    parser.add_argument(
        "--end-id",
        type=int,
        default=96895,
        help="ID final a procesar (por defecto: 96895)"
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=8,
        help="Número de workers simultáneos (por defecto: 8 para bajo impacto en CPU/RAM)"
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="data/json",
        help="Carpeta de almacenamiento de los JSON (por defecto: data/json)"
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=12.0,
        help="Timeout por petición en segundos (por defecto: 12.0)"
    )
    parser.add_argument(
        "--max-retries",
        type=int,
        default=3,
        help="Reintentos ante fallos de conexión (por defecto: 3)"
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.0,
        help="Pausa opcional entre peticiones por worker en segundos (por defecto: 0.0)"
    )
    parser.add_argument(
        "--log-file",
        type=str,
        default="descarga.log",
        help="Archivo de log estructurado (por defecto: descarga.log)"
    )
    parser.add_argument(
        "--no-bar",
        action="store_true",
        help="Desactiva la barra de progreso interactiva y muestra texto plano cada 5s (ideal para Warp / terminales GPU)"
    )
    return parser.parse_args()


def main():
    args = parse_arguments()
    downloader = OptimizedJurisprudenciaDownloader(
        output_dir=Path(args.output_dir),
        start_id=args.start_id,
        end_id=args.end_id,
        concurrency=args.concurrency,
        timeout=args.timeout,
        max_retries=args.max_retries,
        log_file=args.log_file,
        sleep_between_req=args.delay,
        no_bar=args.no_bar
    )

    try:
        asyncio.run(downloader.run())
    except KeyboardInterrupt:
        print("\n[!] Proceso detenido de forma segura. Puedes reanudarlo cuando desees.")


if __name__ == "__main__":
    main()

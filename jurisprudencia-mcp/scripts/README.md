# Pipeline de Scripts — AFIRUIS (`jurisprudencia-mcp`)

Este directorio contiene las utilidades operativas para levantar la API, poblar la base de datos PostgreSQL + `pgvector`, ingerir fuentes oficiales (TSJ, TCP y Lexivox), generar embeddings y ejecutar evaluaciones dogmáticas.

---

## ⚡ Quickstart vs. Pipeline Completo

### Opción A: Quickstart con Dataset Demo (`seed_demo.py`)
Si deseas levantar el entorno rápidamente para pruebas locales o desarrollo frontend sin descargar los corpus históricos completos (~90k resoluciones TSJ + TCP), utiliza el script de semilla demo (si está disponible en tu rama):

```bash
python scripts/seed_demo.py
python scripts/run_api.py
```

### Opción B: Pipeline Completo de Producción
Para construir el corpus jurídico completo desde cero en PostgreSQL + `pgvector`:

1. **Migraciones de esquema** (`scripts/migrations/`)
2. **Ingestión y parseo de fuentes oficiales** (`scripts/ingestion/`)
3. **Segmentación y vectorización** (`scripts/vectorization/`)
4. **Evaluación y benchmarks** (`scripts/eval/`)
5. **Arranque del servidor API** (`scripts/run_api.py`)

---

## 📂 Estructura de Directorios

### 1. Raíz (`scripts/`)
- `run_api.py`: Inicia el servidor FastAPI (`src.api.app:app`) con soporte REST y Server-Sent Events (SSE) en el puerto `8000`.
- `seed_demo.py` *(opcional)*: Carga rápida de un subconjunto de demostración.

### 2. `scripts/migrations/` — Esquema y Vigencia
Scripts SQL y Python para preparar tablas, índices y columnas de vigencia normativa:
- `migracion_tcp_postgres.sql`: Adapta las tablas `resoluciones`, `fichas_jurisprudenciales` y `chunks` para soportar fallos del Tribunal Constitucional Plurinacional (TCP).
- `migracion_arbol_tsj.sql`: Crea las tablas `tsj_arbol_nodos` y `tsj_resolucion_arbol` para la taxonomía oficial del TSJ.
- `migracion_vigencia_normas.py`: Agrega columnas de vigencia (`estado_vigencia`, `modificado_por`, `nota_vigencia`, `texto_historico`) y actualiza el índice `GIN` (`tsvector`) en `normas_articulos`.

### 3. `scripts/ingestion/` — Descarga y Carga Relacional
Pipeline de adquisición desde portales oficiales (TSJ, TCP, Lexivox) y carga en PostgreSQL:
- **TSJ (Sistema Génesis):**
  - `descargar_jurisprudencias.py`: Descarga masiva asíncrona de resoluciones JSON del TSJ.
  - `convertir_json_a_md.py`: Convierte los JSON descargados a Markdown estructurado (`data/md/`).
  - `cargar_metadata_postgres.py`: Carga masiva multihilo de metadatos en `resoluciones` y `fichas_jurisprudenciales`.
  - `extraer_arbol_tsj.py` y `extraer_resoluciones_arbol_tsj.py`: Extraen el árbol de taxonomía jurisprudencial del TSJ y sus resoluciones asociadas.
  - `generar_pdf_jurisprudencia.py`: Genera una ficha PDF individual de un fallo TSJ usando las fuentes tipográficas en `assets/fonts/`.
- **TCP (Tribunal Constitucional Plurinacional):**
  - `descargar_jurisprudencias_tcp.py`: Scraper asíncrono de fichas doctrinales desde `jurisprudencia.tcpbolivia.bo`.
  - `cargar_tcp_postgres.py`: Ingestión rápida de fichas JSON del TCP hacia PostgreSQL.
- **Legislación (Lexivox / Gaceta):**
  - `descargar_normas_lexivox.py`: Descarga códigos y leyes madre de Bolivia desde Lexivox (`data/normativa_cruda/`).
  - `parsear_y_cargar_normas_postgres.py`: Parsea artículos normativos, genera embeddings y los carga en `normas` y `normas_articulos`.
  - `consolidar_normas_vigentes.py`: Aplica reformas y derogaciones vigentes sobre códigos madre (ej. CPP con Ley 1173).
  - `auditar_gaceta_normas.py`: Reporta el estado de vigencia y artículos modificados/derogados en PostgreSQL.
- **Utilidades:**
  - `build_files.py`: Script generador de scaffolding utilizado originalmente para estructurar el módulo `src/api/`.

### 4. `scripts/vectorization/` — Chunking y Embeddings (`pgvector`)
Convierte los documentos cargados en fragmentos indexados con vectores de 1536 dimensiones:
1. `generar_chunks_postgres.py`: Segmenta fichas doctrinales y archivos Markdown del cuerpo procesal en la tabla `chunks`.
2. `vectorizar_openai_postgres.py`: Genera embeddings masivos para `chunks` TSJ usando la API de OpenAI (`text-embedding-3-small`).
3. `vectorizar_tcp_postgres.py`: Genera embeddings para `chunks` del TCP (`origen_chunk = 'tcp_ficha'`).
4. `vectorizar_arbol_tsj.py`: Vectoriza los nodos de `tsj_arbol_nodos` usando `get_embeddings()` de `src/config.py`.
5. `generar_embeddings_postgres.py`: Alternativa local para vectorización batch contra servidores compatibles con OpenAI (LM Studio / Ollama / vLLM).

### 5. `scripts/eval/` — Auditoría Forense y Benchmarks
- `evaluador_juridico.py`: Auditor forense automatizado que evalúa respuestas de AFIRUIS (local, API o archivo JSON) frente a criterios dogmáticos del Derecho Boliviano.
- `benchmark_tcp_comparativa.py`: Compara latencia y relevancia del motor híbrido local de AFIRUIS frente al buscador oficial del TCP.

---

## ⚙️ Variables de Entorno

Todos los scripts de base de datos utilizan la variable `DATABASE_URL` (definida en `.env`, por defecto `postgresql://postgres:postgres@localhost:5434/jurisprudencia_db`) y, según corresponda, `OPENAI_API_KEY`. Ejecuta siempre los scripts desde la raíz `jurisprudencia-mcp/`:

```bash
python scripts/migrations/migracion_vigencia_normas.py
python scripts/ingestion/cargar_metadata_postgres.py
python scripts/vectorization/vectorizar_openai_postgres.py --origen ficha
python scripts/eval/evaluador_juridico.py --query "Despido indirecto" --materia "Social"
```

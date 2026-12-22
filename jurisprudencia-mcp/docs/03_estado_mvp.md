# Estado del MVP Actual y Guía Operativa

**Proyecto:** Sistema Multiagente de Asistencia Legal (Bolivia)  
**Estado:** Base de datos relacional, texto estructurado y capa vectorial 100% integradas.

---

## 1. Inventario de Datos en PostgreSQL

* **Host / Puerto:** `localhost:5434`
* **Base de Datos:** `jurisprudencia_db`
* **Usuario / Clave:** `postgres` / `postgres`

### Resumen de Filas e Índices por Tabla

| Tabla | Total Registros | Propósito y Contenido | Índices Configurados |
| :--- | :--- | :--- | :--- |
| **`resoluciones`** | **90.277** | Metadatos procesales normalizados (Sala, Materia, Demandante, Demandado, Fechas, Magistrado, Estado de estructura). | B-Tree (`nro_resolucion`, `fecha_emision`, `sala`, `materia`, `departamento`). |
| **`fichas_jurisprudenciales`** | **36.504** | Fichas doctrinales estructuradas (Descriptor, Restrictor, Ratio Decidendi, Máxima, Precedente, Síntesis). | B-Tree (`resolucion_id`, `tipo_jurisprudencia`), **GIN (`descriptor`)** para consultas taxonómicas. |
| **`chunks`** | **1.517.432** | Segmentos de texto para recuperación (Doctrina + Cuerpo procesal). | **GIN (`tsv`)** para Full-Text Search BM25 en español. **HNSW (`embedding`)** para búsqueda vectorial con similitud coseno (`vector_cosine_ops`). |

---

## 2. Estado de la Capa de Embeddings

* **Chunks Vectorizados e Indexados:** **`85.965`** (100% de las Fichas Doctrinales).
* **Modelo Utilizado:** `text-embedding-3-small` (OpenAI).
* **Dimensión:** `vector(1536)`.
* **Índice Vectorial Activo:** `idx_chunks_hnsw_cosine` (HNSW).
* **Consumo Total de Tokens:** `20.678.880` tokens (~$0.41 USD).

---

## 3. Organización de Archivos y Scripts del Proyecto

```
jurisprudencia-mcp/
├── .env                                  # Variables de entorno (OPENAI_API_KEY)
├── docker-compose.yml                    # PostgreSQL 16 + pgvector en puerto 5434
├── init_db.sql                           # DDL del esquema relacional y vectorial
├── data/
│   ├── json/                             # 90.277 archivos JSON crudos (Capa 1)
│   └── md/                               # 90.277 archivos Markdown estructurados (Capa 2)
├── docs/                                 # Documentación técnica y reportes
│   ├── README.md                         # Índice general de documentación
│   ├── 01_analisis_corpus_90k.md         # Censo y análisis forense de 90k resoluciones
│   ├── 02_decisiones_arquitectura.md     # Decisiones de ingeniería y diseño
│   └── 03_estado_mvp.md                  # Estado actual del MVP y guía de ejecución
└── scripts/                              # Scripts operativos del pipeline
    ├── descargar_jurisprudencias.py      # Scraper/downloader de Génesis TSJ
    ├── convertir_json_a_md.py            # Conversor HTML/Texto -> Markdown con doble ruta
    ├── cargar_metadata_postgres.py       # Ingesta masiva de metadata relacional en Postgres
    ├── generar_chunks_postgres.py        # Segmentación semántica de chunks en Postgres
    ├── generar_embeddings_postgres.py    # Vectorizador local (Qwen 4B / Matryoshka)
    ├── vectorizar_openai_postgres.py     # Vectorizador concurrente OpenAI (1536d)
    └── generar_pdf_jurisprudencia.py     # Generador de reportes PDF descargables
```

---

## 4. Guía Rápida de Ejecución del Pipeline

Si se requiere volver a desplegar o reproducir el entorno desde cero:

### Paso 1: Levantar la Base de Datos
```bash
docker-compose up -d
```

### Paso 2: Crear el Esquema Inicial
```bash
docker exec -i postgres-jurisprudencia psql -U postgres -d jurisprudencia_db < init_db.sql
```

### Paso 3: Cargar Metadata Relacional (90k resoluciones + 36.5k fichas)
```bash
python scripts/cargar_metadata_postgres.py
```
*(Tarda ~75 segundos)*

### Paso 4: Generar Chunks e Inserción Masiva (1.51M chunks + BM25)
```bash
python scripts/generar_chunks_postgres.py
```
*(Tarda ~7.8 minutos)*

### Paso 5: Vectorizar Fichas Doctrinales con OpenAI (1536d + HNSW)
```bash
python scripts/vectorizar_openai_postgres.py --origen ficha --batch-size 128 --workers 8
```
*(Tarda ~18 minutos, costo ~$0.41 USD)*

---

## 5. Próximos Pasos para el Desarrollo

1. **Implementación de `jurisprudencia_node`:**
   * Crear la herramienta de búsqueda híbrida en Python con **Reciprocal Rank Fusion (RRF)** que consulte `chunks.tsv` y `chunks.embedding`.
2. **Implementación de `grounding_check_node`:**
   * Validador determinístico de citas (garantiza que cada cita en la respuesta final coincida con una resolución recuperada).
3. **Orquestación en LangGraph:**
   * Construcción del grafo `router` ➔ `jurisprudencia_node` / `leyes_node` ➔ `sintesis_node` ➔ `grounding_check_node`.

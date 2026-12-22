# Motor Multiagente y API Jurídica — AFIRUIS (`jurisprudencia-mcp`)

Backend en **Python 3.11+**, **LangGraph**, **FastAPI** y **PostgreSQL 16 + `pgvector`** que impulsa la búsqueda híbrida jurisprudencial/normativa, el análisis dogmático con subsunción fáctica y la auditoría determinística de citas (*grounding*) de **AFIRUIS — Open Law Bolivia**.

---

## 🛠️ Requisitos

- **Python 3.11+**
- **PostgreSQL 16+** con extensión **`pgvector`** (incluido vía Docker en [`docker-compose.yml`](docker-compose.yml) o en el [`../docker-compose.yml`](../docker-compose.yml) de la raíz)
- Clave de API de un proveedor LLM soportado (`OPENAI_API_KEY` o `ANTHROPIC_API_KEY`, o endpoint local compatible como Ollama/vLLM)

---

## 📦 Instalación sin Docker (Entorno Local)

```bash
# 1. Crear y activar entorno virtual
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows PowerShell:
.venv\Scripts\Activate.ps1

# 2. Instalar paquete en modo editable con herramientas de desarrollo (pytest, ruff)
pip install -e ".[dev]"

# Alternativa mínima de runtime:
# pip install -r requirements.txt

# 3. Configurar variables de entorno
cp .env.example .env
```

Edita `.env` con tu `DATABASE_URL` y credenciales de LLM/Embeddings:

- **OpenAI / Compatible (DeepSeek, Ollama, vLLM, Groq):** configura `OPENAI_API_KEY`, `LLM_PROVIDER`, `LLM_MODEL` y opcionalmente `LLM_BASE_URL`.
- **Anthropic Claude:** configura `ANTHROPIC_API_KEY`, `LLM_PROVIDER=anthropic`, `LLM_MODEL=claude-sonnet-5-5` y `LLM_EFFORT=medium` (ver [`docs/06_auditoria_db_y_migracion_claude.md`](docs/06_auditoria_db_y_migracion_claude.md)).
- **Por nodo:** puedes sobrescribir cualquier nodo con `LLM_MODEL_<NODO>`, `LLM_TEMP_<NODO>`, `LLM_EFFORT_<NODO>` o `LLM_BASE_URL_<NODO>`.

---

## 🗄️ Base de Datos y Seed de Demostración

Si no estás usando el `docker compose` completo de la raíz, puedes levantar solo PostgreSQL + `pgvector` en el puerto `5434` y cargar el esquema más el mini-corpus boliviano de demostración:

```bash
# Levantar PostgreSQL + pgvector (puerto host 5434)
docker compose up -d

# Aplicar DDL inicial si la base está vacía
docker exec -i postgres-jurisprudencia psql -U postgres -d jurisprudencia_db < init_db.sql

# Cargar mini-corpus de demostración (funciona con BM25 sin API Keys; agrega --embed para vectores)
python scripts/seed_demo.py
```

Para construir el corpus histórico completo desde fuentes oficiales (TSJ, TCP y Lexivox), consulta [`scripts/README.md`](scripts/README.md).

---

## 🚀 Modos de Ejecución

### 1. CLI Interactivo y Consultas Directas (`src/main.py`)

```bash
# Modo interactivo con memoria multi-turno (comandos 'nueva' para reiniciar, 'salir' para terminar)
python src/main.py

# Consulta jurídica directa con filtro de materia
python src/main.py --query "Requisitos de validez de la anticresis en Bolivia" --materia "Civil"
```

### 2. Servidor API REST y Streaming SSE (`src/api/app.py`)

```bash
# Desarrollo con recarga automática
uvicorn src.api.app:app --host 0.0.0.0 --port 8000 --reload

# O mediante el launcher incluido
python scripts/run_api.py
```

Documentación interactiva disponible en:
- **Swagger UI:** `http://localhost:8000/docs`
- **ReDoc:** `http://localhost:8000/redoc`

---

## 📡 Endpoints Principales

| Método | Ruta | Tipo | Descripción |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/chat` | JSON | Ejecución síncrona del grafo LangGraph; retorna dictamen, nodos ejecutados, métricas y citas verificadas. |
| `POST` | `/api/v1/chat/stream` | SSE Stream | Streaming en vivo de eventos `session`, `status`, `node_timing`, `context`, `routing`, `data`, `token`, `grounding`, `done` y `error`. |
| `GET` | `/api/v1/chat/stream` | SSE Stream | Variante GET compatible con `EventSource` nativo del navegador. |
| `POST` | `/api/v1/jurisprudencia/search` | JSON | Búsqueda híbrida directa (HNSW 1536d + BM25 RRF) sobre PostgreSQL. |
| `GET` | `/api/v1/jurisprudencia/contenido/{identificador}` | JSON | Extrae metadatos, fichas doctrinales, HTML normalizado y texto plano de una resolución por ID o número de resolución. |
| `GET` | `/api/v1/jurisprudencia/render/{identificador}` | HTML | Vista web completa y estilizada de la resolución judicial para embed en `<iframe>` o impresión. |
| `POST` | `/api/v1/leyes/search` | JSON | Búsqueda directa de legislación boliviana. |
| `GET` | `/api/v1/health` | JSON | Estado del servicio, proveedor LLM activo, modelo y conectividad con PostgreSQL. |

Consulta ejemplos detallados en JavaScript, `EventSource`, `cURL` y Python en [`docs/API_SSE_GUIDE.md`](docs/API_SSE_GUIDE.md).

---

## 🧪 Pruebas y Calidad de Código

Las pruebas unitarias offline validan lógica pura (grounding determinístico, enrutamiento, esquemas y herramientas sin depender de red ni de PostgreSQL):

```bash
# Ejecutar suite offline (excluye tests marcados con @pytest.mark.integration)
pytest -v -m "not integration"

# Ejecutar linter de Python
ruff check src tests
```

---

## 📚 Documentación y Recursos

- **[`AGENTS.md`](AGENTS.md)** — Guía maestra del sistema multiagente, grafo LangGraph de 9 nodos y reglas de arquitectura.
- **[`docs/README.md`](docs/README.md)** — Índice de arquitectura, censo del corpus, auditoría DB y guías técnicas.
- **[`scripts/README.md`](scripts/README.md)** — Guía del pipeline completo de ingesta, migraciones, vectorización y evaluación forense.

<div align="center">

<img src="frontend/public/logo.jpg" alt="AFIRUIS — Inteligencia Artificial Legal" width="180" style="border-radius: 16px;" />

# AFIRUIS — Open Law Bolivia

**Infraestructura abierta de IA jurídica verificable para el Derecho del Estado Plurinacional de Bolivia.**  
*Investigación multiagente sobre jurisprudencia oficial (TSJ / TCP) y legislación vigente, con subsunción fáctica y auditoría determinística de citas.*

[![CI](https://github.com/MauCode36/afiruis-open-law/actions/workflows/ci.yml/badge.svg)](https://github.com/MauCode36/afiruis-open-law/actions/workflows/ci.yml)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](jurisprudencia-mcp/pyproject.toml)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](frontend/package.json)
[![LangGraph](https://img.shields.io/badge/Orchestration-LangGraph-1C3C3C)](jurisprudencia-mcp/src/graph.py)
[![PostgreSQL 16 + pgvector](https://img.shields.io/badge/PostgreSQL_16-pgvector-4169E1?logo=postgresql&logoColor=white)](jurisprudencia-mcp/init_db.sql)

[Arquitectura](#-arquitectura-del-sistema) · [Características](#-características-clave) · [Corpus Auditado](#-estado-real-del-corpus-transparencia-técnica) · [Quickstart](#-quickstart-en-3-pasos) · [Open Law](#-extensibilidad-open-law-multi-jurisdicción) · [Roadmap](#-roadmap-público)

</div>

> **English Summary:** **AFIRUIS — Open Law Bolivia** is an open-source, verifiable multi-agent Legal AI monorepo built with **LangGraph**, **PostgreSQL 16 + pgvector** (hybrid HNSW + Spanish BM25 with Reciprocal Rank Fusion), **FastAPI SSE**, and **React 19**. It performs dogmatic case-law decomposition, factual subsumption (`DIRECTO` / `CONEXO_POSTERIOR` / `NO_APLICA`), and **deterministic Python-only citation grounding** (zero LLM-as-judge) over 106k+ Bolivian Supreme Court (TSJ) and Constitutional Court (TCP) rulings plus codified statutes — designed to be extensible to other legal jurisdictions under **Apache 2.0**.

---

## ⚖️ ¿Por qué AFIRUIS? (Manifiesto Open Law)

La inteligencia artificial aplicada al Derecho fracasa cuando opera como una **caja negra** que inventa precedentes o mezcla normas derogadas. Estudios empíricos en sistemas legales comerciales demuestran que incluso herramientas con RAG tradicional pueden alucinar o atribuir erróneamente citas judiciales (*name/cite mismatch*).

**AFIRUIS** nace bajo los principios de **Open Law**:

1. **Acceso Abierto al Conocimiento Jurídico:** El código del motor multiagente, los esquemas de base de datos, los adaptadores de ingesta de fuentes públicas y el cliente web son abiertos bajo licencia **Apache 2.0**.
2. **Transparencia Algorítmica:** Cada etapa —reescritura contextual, enrutamiento, recuperación híbrida, descomposición dogmática y subsunción— se expone en tiempo real mediante eventos SSE y trazas auditables.
3. **Cero Caja Negra:** Cada dictamen muestra el razonamiento jurídico (*Problema Jurídico*, *Ratio Decidendi*, *Tesis*) y abre el documento fuente original lado a lado para verificación humana inmediata.
4. **Grounding Determinístico contra Fuentes Oficiales:** Ninguna cita pasa por fe ciega. Un verificador determinístico en Python puro (sin LLM) contrasta los identificadores citados contra los documentos efectivamente recuperados en esa consulta.

---

## 🏛️ Arquitectura del Sistema

```mermaid
flowchart LR
    UI["Cliente Web React 19 + SSE<br/>(AgentStepTimeline · DogmaticCard · ArtifactPanel)"]
    API["FastAPI REST + SSE<br/>(/api/v1/chat/stream · /jurisprudencia/render)"]

    UI <-->|"HTTP / SSE ReadableStream"| API

    subgraph LG["Grafo LangGraph (9 Nodos · MemorySaver)"]
        direction TB
        CTX["1. context_node<br/>(Memoria multi-turno)"] --> RTR["2. router_node<br/>(Regex Tier 1 + LLM Tier 2)"]
        RTR -->|"Conversación"| CNV["3. conversacion_node"]
        RTR -->|"Fan-Out Paralelo"| JUR["4. jurisprudencia_node"]
        RTR -->|"Fan-Out Paralelo"| LEY["5. leyes_node"]
        JUR --> EST["6. estructuracion_jurisprudencia<br/>(AnalisisFallo concurrente)"]
        LEY --> EST
        EST --> SUB["7. subsuncion_node<br/>(DIRECTO / CONEXO_POSTERIOR / NO_APLICA)"]
        SUB --> SIN["8. sintesis_node<br/>(Dictamen estructurado)"]
        SIN --> GRD["9. grounding_check_node<br/>(Auditoría determinística sin LLM)"]
    end

    API <--> LG

    PG[("PostgreSQL 16 + pgvector<br/>HNSW 1536d + BM25 Spanish (RRF k=60)<br/>TSJ · TCP · Árbol TSJ · Códigos")]
    LEX["Lexivox / Gaceta Oficial<br/>(Respaldo normativo web)"]

    JUR <--> PG
    LEY <--> PG
    LEY <--> LEX
```

---

## ✨ Características Clave

- **Pipeline Multiagente con Subsunción Fáctica:** No se limita a resumir documentos; descompone cada fallo concurrentemente en `AnalisisFallo` (`RatioDecidendi`, `ConciliacionFactica`) y clasifica cada norma y precedente en `DIRECTO`, `CONEXO_POSTERIOR` o `NO_APLICA` para propagar matices obligatorios y evitar falsos umbrales o *overclaims*.
- **RAG Híbrido Paralelo (HNSW + BM25 con RRF):** Combina similitud semántica coseno (`pgvector` 1536d) y coincidencia léxica exacta en español (`tsvector` + índice `GIN`) fusionadas mediante *Reciprocal Rank Fusion* ($k = 60$), permitiendo filtrar por materia sin perder precisión en números de ley o expedientes.
- **Grounding Determinístico sin LLM:** `grounding_check_node` audita citas de Autos Supremos, Sentencias Constitucionales y normativa mediante expresiones regulares y conjuntos exactos sobre las fuentes recuperadas en sesión, adjuntando enlaces oficiales.
- **Model Factory Multi-Proveedor:** Desacoplado en [`jurisprudencia-mcp/src/config.py`](jurisprudencia-mcp/src/config.py); soporta **OpenAI**, **Anthropic Claude** (`ChatAnthropic` con `effort` y `json_schema` nativo), **DeepSeek**, **Ollama**, **vLLM** y **Groq**, con configuración granular por nodo.
- **Streaming SSE en Vivo y Visor Dual:** El cliente web en React 19 muestra paso a paso el nodo en ejecución (`AgentStepTimeline`), tarjetas dogmáticas interactivas (`DogmaticCard`), insignias de auditoría (`GroundingBadges`) y un panel lateral (`ArtifactPanel` + `JurisprudenciaViewer`) con vista web estilizada de resoluciones y fichas doctrinales.

---

## 📊 Estado Real del Corpus (Transparencia Técnica)

En lugar de métricas infladas, reportamos con exactitud las cifras de la auditoría técnica documentada en [`jurisprudencia-mcp/docs/06_auditoria_db_y_migracion_claude.md`](jurisprudencia-mcp/docs/06_auditoria_db_y_migracion_claude.md):

| Tabla / Componente | Volumen Auditado | Estado Real de Indexación y Búsqueda |
| :--- | :--- | :--- |
| **`resoluciones`** | **106.760** (**90.277 TSJ** · **16.483 TCP**) | Metadatos normalizados (sala, materia, fecha, magistrado, partes). |
| **`fichas_jurisprudenciales`** | **52.987 fichas doctrinales** | Máxima, síntesis, ratio decidendi, descriptor, restrictor y precedente. |
| **`chunks` (Fichas)** | **102.448 chunks** (`85.965` TSJ + `16.483` TCP) | **100 % vectorizados** en HNSW (`text-embedding-3-small`, 1536d) + BM25 (`tsvector`). |
| **`chunks` (`cuerpo_fallo`)** | **1.431.467 chunks** | Operan actualmente por búsqueda léxica **BM25**; vectorización completa en roadmap *(~93 % de chunks sin embedding)*. |
| **`tsj_arbol_nodos` / vínculos** | **10.273 nodos** / **216.720 vínculos** | 10 niveles, 12 materias; **100 % de los nodos vectorizados** (herramienta `arbol_tool.py` lista para integrarse al grafo). |
| **`normas` / `normas_articulos`** | **19 códigos y leyes** / **7.068 artículos** | Búsqueda híbrida local en PostgreSQL + respaldo web en tiempo real sobre Lexivox. |

> **Nota sobre datos de desarrollo:** El repositorio no incluye los volcados históricos completos de ~90k+ resoluciones por tamaño; incluye un script idempotente (`scripts/seed_demo.py`) que carga un **mini-corpus boliviano de demostración** funcional de inmediato vía BM25 (sin API Keys obligatorias para indexar).

---

## 🚀 Quickstart en 3 Pasos

### Opción A — Docker Compose (Recomendado)

#### 1. Clonar y configurar variables de entorno
```bash
git clone https://github.com/MauCode36/afiruis-open-law.git
cd afiruis-open-law

cp jurisprudencia-mcp/.env.example jurisprudencia-mcp/.env
cp frontend/.env.example frontend/.env
```
Edita `jurisprudencia-mcp/.env` y configura al menos tu clave de LLM (`OPENAI_API_KEY` o `ANTHROPIC_API_KEY`, o un servidor local compatible en `LLM_BASE_URL`).

#### 2. Levantar el stack y cargar el seed de demostración
```bash
docker compose up -d --build
docker compose exec backend python scripts/seed_demo.py
```
*(Si deseas generar embeddings de demostración en el seed y ya configuraste `OPENAI_API_KEY`, ejecuta `python scripts/seed_demo.py --embed`.)*

#### 3. Acceder a las interfaces
- 🖥️ **Web UI (Cliente React SSE):** [http://localhost:5173](http://localhost:5173)
- 📖 **Documentación Interactiva API (Swagger):** [http://localhost:8000/docs](http://localhost:8000/docs)
- ❤️ **Healthcheck API:** [http://localhost:8000/api/v1/health](http://localhost:8000/api/v1/health)

---

### Opción B — Desarrollo Local (Sin contenedores para Backend/Frontend)

Puedes usar el [`Makefile`](Makefile) de la raíz o ejecutar cada servicio manualmente:

```bash
# Terminal 1: PostgreSQL + pgvector + seed demo
make db-up
make seed

# Terminal 2: Backend FastAPI (requiere Python 3.11+ y pip install -e ".[dev]" en jurisprudencia-mcp/)
make backend-dev

# Terminal 3: Frontend Vite (requiere Node.js 22+ y npm ci en frontend/)
make frontend-dev
```

También puedes usar el motor directamente desde la terminal sin interfaz web:
```bash
cd jurisprudencia-mcp
python src/main.py --query "Requisitos de validez de la anticresis en Bolivia" --materia "Civil"
```

---

## 🌍 Extensibilidad Open Law (Multi-Jurisdicción)

Aunque el corpus actual está curado para el **Estado Plurinacional de Bolivia**, la arquitectura de AFIRUIS separa el núcleo de orquestación de las fuentes jurídicas locales. Adaptar el sistema a otro país o fuero especializado (*Jurisdiction Pack*) requiere intervenir únicamente cuatro puntos:

1. **Adaptadores de Ingesta (`jurisprudencia-mcp/scripts/` y `src/tools/`):** Conectores hacia gacetas oficiales, boletines y portales judiciales públicos de la nueva jurisdicción, respetando metadatos de trazabilidad y enlaces oficiales.
2. **Esquema Normativo y Taxonomía (`init_db.sql` / `tsvector`):** Configuración del diccionario Full-Text (`spanish`, `portuguese`, etc.), jerarquía normativa y materias procesales permitidas.
3. **Prompts Desacoplados (`src/prompts.py`):** Perfiles de identidad, reglas de análisis dogmático y criterios de subsunción propios de la tradición jurídica destino, sin hardcodear artículos ni fallos.
4. **Validadores Determinísticos de Grounding (`src/nodes/grounding_node.py`):** Expresiones regulares para los identificadores oficiales locales (ej. `Sentencia C-XXX/XX`, `Casación N.º XXXX-XXXX`, `STS XXX/XXXX`).

Consulta el detalle completo en [`CONTRIBUTING.md`](CONTRIBUTING.md#5-cómo-crear-un-jurisdiction-pack-open-law) y abre una propuesta usando la plantilla de **Jurisdiction Pack** en [`.github/ISSUE_TEMPLATE/jurisdiction_pack.yml`](.github/ISSUE_TEMPLATE/jurisdiction_pack.yml).

---

## 📁 Estructura del Monorepo

```text
AFIRUIS/
├── frontend/                              # Cliente Web React 19 + Vite 8 + Tailwind CSS v4 + shadcn/ui
│   ├── src/
│   │   ├── components/                    # AgentStepTimeline, DogmaticCard, GroundingBadges, ArtifactPanel, JurisprudenciaViewer
│   │   ├── hooks/                         # useAfiruisStream (SSE), useSessions
│   │   └── services/                      # Cliente REST hacia FastAPI
│   ├── API_SSE_GUIDE.md                   # Guía de consumo SSE
│   └── README.md                          # Documentación técnica del frontend
├── jurisprudencia-mcp/                    # Motor Multiagente LangGraph, FastAPI y Pipeline PostgreSQL
│   ├── src/
│   │   ├── api/                           # Servidor FastAPI, rutas REST y streaming SSE
│   │   ├── nodes/                         # 9 nodos del StateGraph (context, router, jurisprudencia, leyes, estructuración, subsunción, síntesis, grounding)
│   │   ├── tools/                         # Búsqueda híbrida PostgreSQL, Lexivox, Árbol TSJ y renderer HTML
│   │   ├── config.py                      # Model Factory multi-proveedor (OpenAI, Claude, Ollama/DeepSeek)
│   │   ├── graph.py                       # Ensamblado de StateGraph + MemorySaver
│   │   └── main.py                        # CLI interactivo y modo batch
│   ├── scripts/                           # seed_demo.py, ingesta TSJ/TCP/Lexivox, migraciones, vectorización y evaluación
│   ├── tests/                             # Suite de pruebas unitarias offline y eval harness
│   ├── docs/                              # Informes de arquitectura, censo, auditoría DB y guía SSE
│   ├── AGENTS.md                          # Referencia técnica obligatoria del sistema multiagente
│   └── README.md                          # Guía técnica del backend
├── .github/                               # CI (GitHub Actions) y plantillas de Issues/PRs
├── docker-compose.yml                     # Orquestación completa (PostgreSQL + Backend + Frontend)
├── Makefile                               # Atajos de desarrollo y testing
├── CONTRIBUTING.md                        # Guía de contribución y creación de Jurisdiction Packs
├── CODE_OF_CONDUCT.md                     # Código de conducta de la comunidad
├── SECURITY.md                            # Política de divulgación responsable de vulnerabilidades
├── LEGAL_DISCLAIMER.md                    # Descargo de responsabilidad legal
├── LICENSE                                # Licencia Apache 2.0
└── NOTICE                                 # Atribuciones del proyecto
```

---

## 🗺️ Roadmap Público

Prioridades técnicas derivadas de la auditoría en [`jurisprudencia-mcp/docs/06_auditoria_db_y_migracion_claude.md`](jurisprudencia-mcp/docs/06_auditoria_db_y_migracion_claude.md):

1. **Vectorización completa de `cuerpo_fallo`:** Indexar los ~1,43 M de chunks del cuerpo procesal (o secciones `considerando`/`fundamentos` con `halfvec(1536)`) para multiplicar el *recall* semántico en consultas fácticas.
2. **Grafo de líneas jurisprudenciales:** Crear la tabla `relaciones_jurisprudenciales` (fundadora → reiteradora / moduladora) extrayendo citas desde `fichas.precedente` y el cuerpo de los fallos.
3. **Desambiguación de Autos Supremos por Sala (`sala_familia`):** Adoptar clave natural `(fuente, sala_familia, nro_resolucion)` para eliminar la ambigüedad de numeraciones reiniciadas por sala.
4. **Normalización taxonómica y recuperación de `materia`:** Separar `tipo_documento` de `rol_jurisprudencial`, normalizar `tipo_jurisprudencia` a catálogo cerrado e inferir `materia` en el ~30 % de resoluciones con valor nulo.
5. **Integración de `arbol_tool` en el grafo:** Conectar la navegación ontológica de los 10.273 nodos del Árbol TSJ a `jurisprudencia_node` y deduplicar vínculos redundantes a nodos internos.
6. **Grounding normativo exhaustivo y limpieza BM25:** Verificar todos los artículos citados frente a `leyes_results` y excluir cabeceras *boilerplate* repetidas del índice léxico.

---

## 🤝 Contribuir

¡Las contribuciones de ingenieros, juristas e investigadores son bienvenidas!

- Lee [`CONTRIBUTING.md`](CONTRIBUTING.md) para conocer el flujo de trabajo, las convenciones de commits (*Conventional Commits*), las reglas de arquitectura del grafo y cómo empaquetar un *Jurisdiction Pack*.
- Revisa nuestro [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md) y la política de seguridad en [`SECURITY.md`](SECURITY.md).

---

## ⚠️ Descargo de Responsabilidad Legal

AFIRUIS es una herramienta tecnológica de investigación jurídica y recuperación documental asistida por IA. **Sus respuestas no constituyen asesoramiento legal vinculante ni reemplazan el criterio profesional de una abogada o abogado habilitado.** Es responsabilidad exclusiva del usuario verificar la vigencia y texto oficial de toda norma y fallo directamente en la Gaceta Oficial, el TSJ y el TCP.

Lee el aviso completo en **[`LEGAL_DISCLAIMER.md`](LEGAL_DISCLAIMER.md)**.

---

## 📄 Licencia

Distribuido bajo la licencia **Apache License 2.0**. Consulta [`LICENSE`](LICENSE) y [`NOTICE`](NOTICE) para más información.

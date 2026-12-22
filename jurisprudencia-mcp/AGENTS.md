# 🤖 AGENTS.md — Guía Maestra del Sistema Multiagente AFIRUIS

Este documento es la **referencia técnica obligatoria** para cualquier agente de inteligencia artificial o desarrollador que colabore, mantenga o extienda el sistema **AFIRUIS** (Asistente Legal Inteligente para Bolivia — *Open Law Bolivia*).

---

## 🎯 1. Propósito del Sistema

**AFIRUIS** es un sistema multiagente de asistencia e investigación jurídica especializado en el **Derecho del Estado Plurinacional de Bolivia**.

### Objetivos Clave:
1. **Erradicación de Alucinaciones Jurídicas:** Cada precedente del Tribunal Supremo de Justicia (TSJ) o del Tribunal Constitucional Plurinacional (TCP) y cada artículo de ley citado debe contrastarse contra fuentes oficiales indexadas en base de datos o portales normativos en tiempo real.
2. **Rigor Dogmático y Subsunción Fáctica:** Descomponer cada fallo en *Problema Jurídico*, *Ratio Decidendi* y *Conciliación Fáctica*, separando causales sustantivas directas de normas conexas o posteriores para evitar *overclaims*.
3. **Memoria y Contexto Multi-turno:** Permitir diálogos conversacionales continuos donde el usuario pueda formular repreguntas sobre figuras jurídicas ya planteadas.

---

## 📊 2. Estado Auditado del Corpus (PostgreSQL 16 + `pgvector`)

Cifras reales auditadas en [`docs/06_auditoria_db_y_migracion_claude.md`](docs/06_auditoria_db_y_migracion_claude.md):

| Tabla / Componente | Volumen Auditado | Cobertura de Búsqueda |
| :--- | :--- | :--- |
| **`resoluciones`** | **106.760 resoluciones** (**90.277 TSJ** + **16.483 TCP**) | Metadatos relacionales (sala, materia, fecha, magistrado, partes). |
| **`fichas_jurisprudenciales`** | **52.987 fichas doctrinales** | Máxima, síntesis, ratio decidendi, descriptor, restrictor, precedente. |
| **`chunks`** | **1.533.915 chunks totales** | **102.448 chunks de fichas vectorizados** (`85.965` `ficha` TSJ + `16.483` `tcp_ficha` TCP en HNSW 1536d) + **1.431.467 chunks de `cuerpo_fallo`** operando actualmente por **BM25 (`tsvector` español)** *(vectorización completa de `cuerpo_fallo` en roadmap)*. |
| **`tsj_arbol_nodos` / `tsj_resolucion_arbol`** | **10.273 nodos** (10 niveles, 12 materias) / **216.720 vínculos** | 100 % de los nodos del Árbol TSJ vectorizados (accesibles vía `src/tools/arbol_tool.py`). |
| **`normas` / `normas_articulos`** | **19 códigos y leyes** / **7.068 artículos** | Códigos madre bolivianos indexados con búsqueda híbrida local (HNSW + BM25) y respaldo web en Lexivox. |

---

## 🛠️ 3. Stack Tecnológico

| Capa | Tecnología / Herramienta | Función en AFIRUIS |
| :--- | :--- | :--- |
| **Lenguaje** | **Python 3.11+** | Base de ejecución del pipeline, CLI, API y scripts. |
| **API & Streaming** | **FastAPI + Uvicorn + SSE** | API REST y Server-Sent Events en tiempo real (`src/api/`). |
| **Orquestador de Agentes** | **LangGraph / LangChain Core** | Grafo de estados (`StateGraph`), fan-out/fan-in y persistencia por `thread_id`. |
| **Base de Datos** | **PostgreSQL 16 + `pgvector`** | Almacenamiento unificado relacional, FTS y vectorial. |
| **Búsqueda Vectorial** | **HNSW (Cosine Distance `<=>`)** | Índice vectorial de 1536 dimensiones (`text-embedding-3-small`). |
| **Búsqueda Léxica** | **PostgreSQL Full-Text Search (BM25)** | Índice `GIN` sobre columnas `tsvector` en español (`spanish`). |
| **Fusión de Rankings** | **Reciprocal Rank Fusion (RRF, $k=60$)** | $\text{RRF}(d) = \frac{1}{60 + \text{rank}_{\text{BM25}}(d)} + \frac{1}{60 + \text{rank}_{\text{Vector}}(d)}$. |
| **Motor Web / Legislación** | **`ddgs` + `BeautifulSoup4` + `httpx`** | Búsqueda y scraping en vivo sobre [Lexivox.org](https://www.lexivox.org) y Gaceta Oficial como respaldo. |
| **Model Factory Multi-Proveedor** | **OpenAI / Anthropic Claude / OpenAI-Compatible** | Desacoplado en [`src/config.py`](src/config.py): soporta **OpenAI**, **Anthropic Claude** (`ChatAnthropic` con `effort` y `json_schema` nativo vía `get_structured_llm`), **DeepSeek**, **Ollama**, **vLLM** y **Groq**. |
| **Checkpointer de Memoria** | **`MemorySaver` (LangGraph)** | Persistencia de sesiones multi-turno mediante `thread_id`. |

---

## 🏛️ 4. Arquitectura del Grafo (LangGraph Workflow)

Definido en [`src/graph.py`](src/graph.py):

```mermaid
flowchart TD
    START([START: Consulta del Usuario]) --> context_node[context_node: Query Rewriter & Memoria]
    context_node --> router_node[router_node: Enrutador Híbrido Regex + LLM]

    router_node -->|selected_nodes: conversacion_node| conversacion_node[conversacion_node: AFIRUIS Saludos / Ayuda]
    router_node -->|selected_nodes: jurisprudencia_node| jurisprudencia_node[jurisprudencia_node: Tool Calling Postgres]
    router_node -->|selected_nodes: leyes_node| leyes_node[leyes_node: Códigos Locales + Lexivox]
    router_node -->|selected_nodes: ambos en paralelo| FanOut[Fan-Out Paralelo]

    FanOut --> jurisprudencia_node
    FanOut --> leyes_node

    conversacion_node --> END([END: Respuesta Directa])

    jurisprudencia_node --> estructuracion_jurisprudencia[estructuracion_jurisprudencia_node: AnalisisFallo Concurrente]
    leyes_node --> estructuracion_jurisprudencia
    estructuracion_jurisprudencia --> subsuncion_node[subsuncion_node: Encaje Fáctico y Matices]
    subsuncion_node --> sintesis_node[sintesis_node: Dictamen Estructurado]

    sintesis_node --> grounding_check_node[grounding_check_node: Verificador Determinístico]
    grounding_check_node --> END
```

---

## 📂 5. Estructura del Código Fuente (`src/`)

```text
src/
├── __init__.py
├── config.py                                  # Model Factory multi-proveedor (OpenAI, Claude, Ollama/DeepSeek) y get_structured_llm
├── prompts.py                                 # Centralización de identidad AFIRUIS y prompts del sistema
├── schemas.py                                 # Esquemas Pydantic (AnalisisFallo, RatioDecidendi, ConciliacionFactica)
├── state.py                                   # Definición de LegalGraphState con anotaciones de concurrencia
├── graph.py                                   # StateGraph, MemorySaver y compilación de legal_assistant_app
├── main.py                                    # CLI interactivo y punto de entrada por línea de comandos
├── api/
│   ├── __init__.py
│   ├── app.py                                 # Instancia FastAPI, CORS y documentación OpenAPI (/docs)
│   ├── routes.py                              # Endpoints REST (/chat, /jurisprudencia/*, /leyes/search, /health) y SSE (/chat/stream)
│   ├── schemas.py                             # Contratos Pydantic de entrada/salida de la API
│   └── stream_service.py                      # Orquestación asíncrona de eventos SSE (session, status, routing, data, token, grounding, done)
├── tools/
│   ├── __init__.py
│   ├── jurisprudencia_tool.py                 # Búsqueda híbrida (Postgres HNSW + BM25 RRF) y ficha completa
│   ├── leyes_tool.py                          # Búsqueda híbrida en códigos locales (normas_articulos) + Lexivox
│   ├── arbol_tool.py                          # Búsqueda ontológica híbrida sobre los 10.273 nodos del Árbol TSJ
│   └── jurisprudencia_renderer.py             # Normalización HTML/Markdown/Texto y vista web renderizada de fallos
└── nodes/
    ├── __init__.py
    ├── context_node.py                        # Reformulador de consultas con memoria de turnos previos
    ├── router_node.py                         # Enrutador híbrido de 2 niveles (Regex Tier 1 + LLM Tier 2)
    ├── conversacion_node.py                   # Gestión de saludos y orientación con persona AFIRUIS
    ├── jurisprudencia_node.py                 # Agente de doctrina TSJ/TCP con Tool Calling
    ├── leyes_node.py                          # Agente de legislación local + Lexivox con Tool Calling
    ├── estructuracion_jurisprudencia_node.py  # Descomposición dogmática concurrente (AnalisisFallo)
    ├── subsuncion_node.py                     # Clasificación fáctica (DIRECTO / CONEXO_POSTERIOR / NO_APLICA) y matices obligatorios
    ├── sintesis_node.py                       # Redactor de dictámenes estructurados con matices de subsunción
    └── grounding_node.py                      # Verificador determinístico de citas oficiales (cero LLM)
```

---

## 📋 6. Estado Compartido (`LegalGraphState`)

Ubicado en [`src/state.py`](src/state.py):

```python
class LegalGraphState(TypedDict):
    messages: Annotated[List[AnyMessage], add_messages]          # Historial persistido en la sesión
    query: str                                                  # Consulta cruda actual
    contextualized_query: str                                   # Consulta auto-contenida reformulada
    materia_filter: Optional[str]                               # Filtro procesal opcional (Civil, Penal, Social, etc.)
    selected_nodes: List[str]                                   # Array de nodos seleccionados por el router
    jurisprudencia_results: Annotated[List[Dict], operator.add] # Resultados acumulados de Postgres
    analisis_estructurado: Annotated[List[AnalisisFallo], operator.add] # Fallos descompuestos dogmáticamente
    leyes_results: Annotated[List[Dict], operator.add]          # Resultados acumulados de normas locales / Lexivox
    subsuncion_analisis: Optional[List[Dict[str, Any]]]         # Evaluación de encaje fáctico y matices obligatorios
    fuentes_sustantivas_directas: Optional[List[Dict[str, Any]]] # Fuentes que configuran la causal de fondo
    fuentes_consecuencia_procesal: Optional[List[Dict[str, Any]]] # Normas de trámite previo, finiquito o liquidación posterior
    sintesis: str                                               # Borrador del dictamen jurídico
    grounding_passed: bool                                      # True si todas las citas existen en las fuentes
    verified_citations: List[Dict[str, str]]                    # Resoluciones validadas y enlaces oficiales
    final_answer: str                                           # Respuesta final enviada al usuario
    errors: Annotated[List[str], operator.add]                  # Registro de errores no bloqueantes
```

---

## 🛡️ 7. Reglas de Desarrollo para Agentes y Desarrolladores

Cuando modifiques o extiendas el sistema, **debes cumplir estrictamente estas reglas**:

### Regla 1: Desacoplamiento de Modelos (Model Factory)
* **NUNCA** instancies directamente `ChatOpenAI(...)`, `ChatAnthropic(...)` ni clientes HTTP directos dentro de los nodos.
* **SIEMPRE** invoca `get_llm(...)`, `get_structured_llm(llm, schema)` y `get_embeddings()` de [`src/config.py`](src/config.py). Esto permite conmutar entre OpenAI, Anthropic Claude, DeepSeek, vLLM u Ollama desde `.env` (incluso por nodo vía `LLM_MODEL_<NODO>` y `LLM_EFFORT_<NODO>`).

### Regla 2: Inyección de Prompts Centralizada
* **NUNCA** incrustes cadenas de prompts largas directamente en la lógica de los nodos.
* **SIEMPRE** declara y modifica los prompts dentro de [`src/prompts.py`](src/prompts.py) manteniendo la identidad de **AFIRUIS**.

### Regla 3: Enrutamiento por Array Dinámico
* El `router_node` nunca debe devolver cadenas rígidas como `"ambos"`.
* Debe devolver una lista `selected_nodes: List[str]` (ej: `['jurisprudencia_node', 'leyes_node']`). Si agregas un nuevo nodo, regístralo en `RouterDecision` y en [`src/graph.py`](src/graph.py).

### Regla 4: Integridad del Verificador de Grounding
* El `grounding_check_node` **DEBE PERMANECER DETERMINÍSTICO EN PYTHON PURO (SIN LLM)**.
* Nunca uses un LLM para auditar al propio LLM. La comprobación de números de Auto Supremo, SCP y artículos de ley se realiza mediante expresiones regulares y conjuntos determinísticos de identificadores recuperados.

### Regla 5: Eficiencia de Contexto y Memoria
* No guardes el texto crudo completo de miles de chunks en `messages`.
* En `messages` solo deben residir los objetos `HumanMessage` y `AIMessage` limpios de cada turno, dejando que `context_node` reformule las preguntas de seguimiento de forma concisa.

### Regla 6: Documentación Obligatoria y Scripts
* Todo nuevo script operativo debe ubicarse dentro de [`scripts/`](scripts/README.md) según su categoría (`ingestion/`, `migrations/`, `vectorization/`, `eval/`).
* Todo reporte, auditoría o decisión arquitectónica debe documentarse en formato Markdown dentro de [`docs/`](docs/README.md).
* Cada función o herramienta debe contar con su correspondiente docstring en español con tipos e instrucciones de uso para Tool Calling.

### Regla 7: Prohibición de Hardcoding Normativo en Prompts
* **NUNCA** hardcodees una norma, artículo de ley o número de Auto Supremo específico en el system prompt de AFIRUIS ni en las herramientas de jurisprudencia o leyes para forzar el paso de una prueba.

---

## 🚀 8. Comandos Operativos Clave

```bash
# Asistente interactivo por CLI
python src/main.py

# Consulta jurídica directa por CLI
python src/main.py --query "Requisitos de validez de la anticresis en Bolivia" --materia "Civil"

# Levantar servidor API REST + SSE (FastAPI)
uvicorn src.api.app:app --host 0.0.0.0 --port 8000 --reload
# o: python scripts/run_api.py

# Cargar mini-corpus de demostración (BM25 sin API Keys; agregar --embed para vectores)
python scripts/seed_demo.py

# Vectorizar lotes de fichas en PostgreSQL
python scripts/vectorization/vectorizar_openai_postgres.py --origen ficha

# Ejecutar pruebas unitarias offline y linter
pytest -v -m "not integration"
ruff check src tests
```

---

## 🕵️ 9. Subagente Evaluador Forense del Workspace (`evaluador_juridico`)

- **Ubicación en el Workspace:** [`.agents/agents/evaluador_juridico/agent.md`](.agents/agents/evaluador_juridico/agent.md) y [`.agents/skills/evaluador-juridico/SKILL.md`](.agents/skills/evaluador-juridico/SKILL.md).
- **Propósito:** Auditor Forense y Revisor Dogmático especializado en el Derecho del Estado Plurinacional de Bolivia (TSJ / TCP).
- **Uso:** Recibe la consulta jurídica y la respuesta emitida por AFIRUIS para auditar contradicciones internas, fidelidad de la *ratio decidendi* fáctica, exactitud normativa de artículos y otorgar una calificación sobre 10.

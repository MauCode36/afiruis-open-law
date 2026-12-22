# Guía de Contribución a AFIRUIS — Open Law Bolivia

¡Gracias por tu interés en contribuir a **AFIRUIS**! Este proyecto construye infraestructura abierta de investigación jurídica asistida por inteligencia artificial con enfoque en rigor documental, trazabilidad de fuentes y extensibilidad hacia otras jurisdicciones (*Open Law*).

Antes de enviar código o abrir un Pull Request, revisa el [Código de Conducta](CODE_OF_CONDUCT.md), el [Descargo de Responsabilidad Legal](LEGAL_DISCLAIMER.md) y la [Política de Seguridad](SECURITY.md).

---

## 1. Requisitos del Entorno Local

El monorepo se compone de dos aplicaciones principales:

- **Backend (`jurisprudencia-mcp/`):**
  - Python **3.11+**
  - PostgreSQL **16+** con extensión **`pgvector`** (búsqueda vectorial HNSW + búsqueda léxica FTS/BM25 en español)
  - `pip` o `uv` para gestión de dependencias
  - `ruff` y `pytest` para linting y pruebas unitarias
- **Frontend (`frontend/`):**
  - Node.js **22+** y `npm`
  - `oxlint` / scripts de lint y build configurados en `frontend/package.json`

### Configuración rápida

```bash
# Backend
cd jurisprudencia-mcp
python -m venv .venv
# Linux/macOS: source .venv/bin/activate | Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"   # o: pip install -r requirements.txt pytest ruff
cp .env.example .env      # Configura tus variables locales sin subir .env a Git

# Frontend
cd ../frontend
npm ci
```

---

## 2. Calidad de Código, Linters y Pruebas

Todo cambio debe pasar las mismas verificaciones ejecutadas en la integración continua (CI):

### Backend (`jurisprudencia-mcp/`)

```bash
ruff check src tests
pytest -v -m "not integration"
```

### Frontend (`frontend/`)

```bash
npm run lint     # Ejecuta oxlint u otros chequeos configurados
npm run build    # Verifica compilación limpia de TypeScript / Vite
```

> **Nota:** Las pruebas de integración marcadas con `@pytest.mark.integration` requieren una base de datos PostgreSQL activa o acceso a proveedores externos; las pruebas unitarias deben poder ejecutarse sin dependencias de red reales.

---

## 3. Convención de Commits (Conventional Commits)

Utilizamos [Conventional Commits](https://www.conventionalcommits.org/) para mantener un historial claro y automatizable:

- `feat(backend): ...` — Nueva funcionalidad (ej. nuevo nodo, herramienta o endpoint)
- `feat(frontend): ...` — Mejora visual o funcional en la interfaz React
- `feat(jurisdiction): ...` — Nuevo *Jurisdiction Pack* o adaptación normativa
- `fix(...): ...` — Corrección de errores
- `docs(...): ...` — Actualización de documentación o reportes en `docs/`
- `refactor(...): ...` — Refactorización sin cambio de comportamiento externo
- `test(...): ...` — Adición o corrección de pruebas
- `ci(...): ...` — Cambios en workflows de GitHub Actions o tooling
- `chore(...): ...` — Tareas de mantenimiento general

Ejemplos:
```text
feat(grounding): validar citas de sentencias constitucionales del TCP
fix(frontend): corregir renderizado de citas verificadas en vista móvil
docs(jurisdiction): agregar guía de empaquetado para tribunales provinciales
```

---

## 4. Reglas Obligatorias de Arquitectura y Desarrollo

Las contribuciones al backend en `jurisprudencia-mcp/` deben respetar estrictamente las reglas del proyecto:

1. **Desacoplamiento de Modelos (Model Factory):**
   - **Nunca** instancies `ChatOpenAI(...)` ni clientes LLM directamente dentro de nodos o herramientas.
   - Usa siempre `get_llm(temperature=...)` y `get_embeddings()` desde `src/config.py`.
2. **Centralización de Prompts:**
   - Todos los prompts del sistema viven en `src/prompts.py`. No incrustes prompts extensos dentro de los archivos de nodos.
3. **Prohibición de Hardcoding Normativo:**
   - **Nunca** hardcodees artículos específicos, números de leyes o precedentes dentro de los *system prompts* o herramientas para forzar el resultado de una evaluación o prueba. La recuperación debe ser genuina desde base de datos o fuentes oficiales.
4. **Verificador de Grounding Determinístico (Cero LLM):**
   - El nodo `grounding_check_node` debe permanecer **100 % determinístico en Python puro** (expresiones regulares, validación exacta de identificadores y contraste contra documentos recuperados). Nunca utilices un LLM para auditar las citas de otro LLM.
5. **Enrutamiento por Array Dinámico:**
   - El router debe devolver una lista explícita de nodos (`selected_nodes: List[str]`), evitando etiquetas rígidas acopladas a pares específicos.
6. **Higiene de Estado y Memoria:**
   - Mantén `messages` limpio (`HumanMessage` y `AIMessage` concisos) sin volcar miles de *chunks* crudos en el historial conversacional.
7. **Documentación y Scripts:**
   - Scripts auxiliares van en `jurisprudencia-mcp/scripts/`; documentación técnica y reportes de decisiones en `jurisprudencia-mcp/docs/`. Todas las funciones y herramientas deben incluir docstrings claros en español con tipos e instrucciones de uso.

---

## 5. Cómo crear un *Jurisdiction Pack* (Open Law)

AFIRUIS está diseñado con una arquitectura desacoplada para que la comunidad **Open Law** pueda adaptar el motor a otros países, fueros o tribunales (por ejemplo, Colombia, Perú, Argentina, Chile, México, España o jurisdicciones especializadas).

Un **Jurisdiction Pack** agrupa todo lo necesario para adaptar el pipeline sin romper el núcleo de LangGraph:

### Componentes de un Jurisdiction Pack

1. **Propuesta y Alcance (Issue previo):**
   - Abre un Issue usando la plantilla **Jurisdiction Pack** (`.github/ISSUE_TEMPLATE/jurisdiction_pack.yml`) indicando país/jurisdicción, tribunales y fuentes oficiales públicas (gacetas oficiales, portales de jurisprudencia), formato de identificadores oficiales y licencia/dominio público de los textos.
2. **Adaptadores de Ingesta y Legislación (`tools/`):**
   - Implementa conectores hacia las fuentes oficiales públicas de la jurisdicción (por ejemplo, reemplazando o complementando `leyes_tool.py` y los scripts de ingesta vectorial) respetando *rate limits*, metadatos oficiales (número de resolución, sala, fecha, enlace oficial) y esquema en PostgreSQL + `pgvector`.
3. **Configuración de Idioma y Taxonomía Procesal:**
   - Define la configuración de análisis de texto completo (`tsvector` en el idioma correspondiente, p. ej., `spanish` o `portuguese`), las materias procesales permitidas para `materia_filter` y la jerarquía normativa aplicable (Constitución, códigos, leyes, decretos, jurisprudencia vinculante).
4. **Identidad y Prompts Desacoplados (`prompts.py`):**
   - Adapta las plantillas de contexto, enrutamiento y síntesis en `src/prompts.py` mediante perfiles configurables por jurisdicción, **sin hardcodear artículos ni fallos específicos**.
5. **Reglas Determinísticas de Grounding (`grounding_node.py`):**
   - Agrega los patrones regex y validadores de identificadores propios de la jurisdicción (por ejemplo, `Sentencia C-XXX/XX` en Colombia, `Casación N.º XXXX-XXXX` en Perú, `Auto Supremo N.º XXX/XXXX` en Bolivia) para garantizar verificación determinística contra los documentos recuperados.
6. **Conjunto de Pruebas y Auditoría Forense:**
   - Incluye pruebas unitarias de regex/grounding (sin red) y casos de validación documentados para comprobar la fidelidad entre la *ratio decidendi* recuperada y la síntesis emitida.

---

## 6. Flujo para Enviar un Pull Request

1. Haz un *fork* del repositorio y crea una rama descriptiva (`feat/mi-mejora` o `fix/mi-correccion`).
2. Verifica localmente los linters y pruebas (`ruff`, `pytest`, `npm run lint`, `npm run build`).
3. Asegúrate de que no existan secretos, archivos `.env`, datos masivos ni expedientes con datos personales reales en tu commit.
4. Abre el Pull Request completando la plantilla `.github/PULL_REQUEST_TEMPLATE.md` y enlazando el Issue correspondiente.

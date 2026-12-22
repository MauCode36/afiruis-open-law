# 05 — Guía de Agentes y Desarrollo (Referencia)

La guía maestra oficial para agentes de inteligencia artificial y desarrolladores del motor **AFIRUIS** se mantiene centralizada en el archivo raíz del backend para evitar duplicidad y divergencias:

👉 **[`AGENTS.md` (Guía Maestra del Sistema Multiagente AFIRUIS)](../AGENTS.md)**

---

## Contenido Cubierto en `../AGENTS.md`

- **Propósito y objetivos del sistema** (cero alucinaciones, rigor dogmático, memoria multi-turno).
- **Cifras auditadas del corpus PostgreSQL + `pgvector`** (resoluciones TSJ/TCP, fichas doctrinales, estado real de embeddings vs. BM25, Árbol TSJ y normativa).
- **Stack tecnológico y Model Factory multi-proveedor** (`OpenAI`, `Anthropic Claude`, `DeepSeek`, `Ollama/vLLM`).
- **Diagrama del `StateGraph` de LangGraph**, estructura de [`../src/`](../src/) y definición de `LegalGraphState`.
- **Reglas obligatorias de desarrollo** (desacoplamiento de modelos, prompts centralizados, grounding determinístico sin LLM, prohibición de hardcoding normativo).
- **Comandos operativos y subagente auditor** ([`../.agents/agents/evaluador_juridico/agent.md`](../.agents/agents/evaluador_juridico/agent.md)).

Para guías de contribución general al monorepo (commits, PRs, *Jurisdiction Packs* Open Law), consulta también [`../../CONTRIBUTING.md`](../../CONTRIBUTING.md).

# 📚 Índice de Documentación Técnica — AFIRUIS

Este directorio centraliza la documentación arquitectónica, auditorías de datos, guías de API y reportes técnicos del motor backend de **AFIRUIS — Open Law Bolivia**.

---

## 📑 Contenido del Directorio `docs/`

| Documento | Descripción |
| :--- | :--- |
| **[`ARCHITECTURE.md`](ARCHITECTURE.md)** | Informe conceptual de arquitectura: justificación de base propia vectorizada, ingesta por capas, chunking y búsqueda híbrida BM25 + embeddings con RRF. |
| **[`01_analisis_corpus_90k.md`](01_analisis_corpus_90k.md)** | Censo forense inicial del corpus TSJ (90.277 resoluciones, 99.84 % estructuración, 138 fallbacks y recuento de tokens). |
| **[`02_decisiones_arquitectura.md`](02_decisiones_arquitectura.md)** | Decisiones técnicas de ingeniería: PostgreSQL 16 + `pgvector` unificado, embeddings 1536d, RRF y rechazo del filtro `bajo_valor`. |
| **[`03_estado_mvp.md`](03_estado_mvp.md)** | Inventario inicial del MVP, índices HNSW y GIN, tablas y pasos de despliegue del pipeline. |
| **[`04_walkthrough_langgraph.md`](04_walkthrough_langgraph.md)** | Recorrido de implementación del grafo en LangGraph con memoria multi-turno (`MemorySaver`). |
| **[`05_guia_agentes_y_desarrollo.md`](05_guia_agentes_y_desarrollo.md)** | Referencia hacia [`../AGENTS.md`](../AGENTS.md) con reglas de desarrollo y directrices para agentes IA. |
| **[`06_auditoria_db_y_migracion_claude.md`](06_auditoria_db_y_migracion_claude.md)** | Auditoría completa del estado actual de PostgreSQL (106.760 resoluciones, brecha de embeddings en `cuerpo_fallo`, roadmap priorizado) y migración multi-proveedor a Anthropic Claude. |
| **[`API_SSE_GUIDE.md`](API_SSE_GUIDE.md)** | Especificación de endpoints REST, renderizado HTML de resoluciones y protocolo Server-Sent Events (SSE) en vivo. |

---

## 🤖 Referencias Complementarias

- **[`AGENTS.md`](../AGENTS.md)** — Guía maestra del sistema multiagente, estructura actualizada de `src/`, estado compartido y reglas obligatorias de desarrollo.
- **[`scripts/README.md`](../scripts/README.md)** — Documentación del pipeline de scripts (`seed_demo.py`, ingesta, migraciones, vectorización y evaluación forense).
- **[`README.md` (Backend)](../README.md)** — Guía de instalación, ejecución CLI/API y pruebas unitarias de `jurisprudencia-mcp`.

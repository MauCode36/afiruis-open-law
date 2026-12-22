# 06 — Migración a Claude Sonnet 5.5 y Auditoría de la Base de Datos

Fecha: 2026-10-31

## 1. Migración del LLM a Claude Sonnet 5.5 (effort `medium`)

### Configuración (`.env`)
```
LLM_PROVIDER=anthropic
LLM_MODEL=claude-sonnet-5-5
LLM_EFFORT=medium
ANTHROPIC_API_KEY=...
```
Los modelos OpenAI previos quedan comentados con el prefijo `# [openai-rollback]`. Los **embeddings siguen en OpenAI** (`text-embedding-3-small`): todos los vectores de la DB están en ese espacio y Anthropic no ofrece embeddings.

### Cambios de código
| Archivo | Cambio | Motivo |
|---|---|---|
| `src/config.py` | Rama `ChatAnthropic` en `get_llm` (se activa si el modelo empieza con `claude`), `output_config={"effort": ...}`, `LLM_EFFORT` por nodo (`LLM_EFFORT_SINTESIS=high`, etc.) | Sonnet 5.5 rechaza `temperature`; la profundidad se controla con `effort` |
| `src/config.py` | Nuevo `get_structured_llm(llm, schema)` | Sonnet 5.5 rechaza `tool_choice` forzado (lo que usa `method="function_calling"`) → en Claude se usa `json_schema` (structured outputs nativos) |
| 5 nodos | `llm.with_structured_output(...)` → `get_structured_llm(llm, ...)` | idem |
| `context_node`, `conversacion_node`, `sintesis_node` | `response.content` → `response.text` | En Claude `content` es una lista de bloques (thinking + texto) |

### Prueba end-to-end
`python src/main.py --query "plazo de prescripción de la acción de nulidad de compraventa" --materia Civil`
→ OK en 77 s, ruta `jurisprudencia_node + leyes_node`, grounding aprobado, dictamen correcto (Art. 552 imprescriptible vs Art. 556 anulabilidad 5 años).

Observaciones de la prueba:
- El dictamen cita Arts. 547, 551, 552, 555 CC pero la sección "Normativa Oficial Consultada" sólo lista el Art. 556 → el `grounding_check_node` no está verificando todos los artículos citados contra `leyes_results` (o los lista parcialmente).
- Sólo 1 precedente recuperado para una pregunta muy frecuente → síntoma de la brecha de embeddings (§2.1).

## 2. Auditoría de la DB

| Tabla | Filas |
|---|---|
| resoluciones | 106.760 (TSJ 90.277 · TCP 16.483) |
| fichas_jurisprudenciales | 52.987 |
| chunks | 1.533.915 |
| tsj_arbol_nodos | 10.273 (10 niveles, 12 materias) |
| tsj_resolucion_arbol | 216.720 vínculos |
| normas / normas_articulos | 19 / 7.068 |

### 2.1 🔴 Crítico — el 93 % de los chunks NO tiene embedding
| origen_chunk | sin embedding | total |
|---|---|---|
| cuerpo_fallo | **1.431.467** | 1.431.467 |
| ficha | 0 | 85.965 |
| tcp_ficha | 0 | 16.483 |

La búsqueda vectorial (HNSW) sólo ve fichas; el texto completo de los fallos sólo es alcanzable por BM25. Por eso la rama vectorial del RRF trae poco para consultas fácticas. AGENTS.md afirma "1.517.432 chunks vectorizados", lo cual no es cierto.

- Costo de vectorizar: ~361 M tokens × US$0,02/M ≈ **US$ 7** (≈ US$ 3,6 con Batch API).
- Costo de almacenamiento: ~8,8 GB de vectores float32 + índice HNSW. Alternativa: columna `halfvec(1536)` (la mitad) o vectorizar sólo las secciones `considerando`/`fundamentos`.

### 2.2 🔴 El número de Auto Supremo no es una clave única
Cada sala reinicia su numeración: hay 20.760 pares `(fuente, nro_resolucion)` repetidos. Al resolver citas "Auto Supremo N° X/AAAA", el **94 % son ambiguas** si no se considera la sala.
- Impacto: cualquier lógica que identifique un AS sólo por número (citas, enlaces, deduplicación) puede apuntar a la resolución equivocada.
- Además: 55 registros basura (`AS/000-/undefined`) y duplicados TCP como `SCP 2055/2012` ×66.

### 2.3 🟠 Metadatos incompletos o sin normalizar
- `materia` nula en **32.322** resoluciones (30 %) → el filtro `materia_filter` las excluye en silencio.
- `sala` fragmentada: `Sala Civil`, `Sala Civil 1`, `Sala Civil Liquidadora`... (falta una columna `sala_familia`).
- `tipo_resolucion` mezcla dos dimensiones: tipo de documento (`Auto Supremo`, `Sentencia`) y rol jurisprudencial (`Fundadora`, `Confirmadora`, `Moduladora`...).
- `tipo_jurisprudencia` (fichas) con sinónimos: `Reiteradora` (18.938) vs `Jurisprudencia precedencial reiteradora` (14.147); 15.962 nulos.
- 58.847 resoluciones (55 %) sin ficha; 3.988 sin contenido; 34 con contenido pero sin chunks.
- 33.898 textos de chunk duplicados exactos (cabeceras y fórmulas repetidas) → ruido en BM25 y en el top-k.

### 2.4 Relaciones entre jurisprudencias
**Lo que existe:**
- Árbol TSJ consistente: 0 nodos sin embedding, `num_subnodos` correcto, 100 % de los vínculos enlazados a `resoluciones`.
- Sólo 31.401 de 90.277 AS (35 %) están en el árbol.
- El 85 % de los vínculos apunta a nodos internos (la resolución se repite en sus ancestros: mediana de 6 nodos por resolución). Es redundante: basta con guardar la hoja y derivar los ancestros con `path`.
- 334 hojas sin resoluciones.
- **`arbol_tool` está exportado pero ningún nodo del grafo lo usa.**

**Lo que no existe:** un grafo de citas entre resoluciones (fundadora → reiteradora/moduladora). Hoy la relación vive como texto libre en `fichas.precedente`:
- 5.470 fichas citan 8.068 AS en `precedente`.
- Resolviendo con (número, año, **sala de la resolución citante**): **55 % se resuelven de forma unívoca**, 43 % no se encuentran (probablemente Corte Suprema antes de 2012, otra sala o variantes de nombre de sala).
- Unos 52 mil chunks de `cuerpo_fallo` contienen "Auto Supremo N..." → fuente mucho mayor de citas.

## 3. Puntos de mejora priorizados

| # | Mejora | Impacto | Esfuerzo |
|---|---|---|---|
| 1 | Vectorizar los `cuerpo_fallo` (o sus secciones clave) con Batch API | Recall vectorial ×10 en hechos | Bajo (US$ 4–7 + horas de cómputo) |
| 2 | Tabla `relaciones_jurisprudenciales(origen_id, destino_id, tipo, fuente_extraccion, confianza)` poblada desde `precedente` + cuerpo de fallos, resolviendo con número + año + `sala_familia` | Líneas jurisprudenciales reales, "¿sigue vigente este precedente?", ranking por autoridad (citas entrantes) | Medio |
| 3 | Columna `sala_familia` normalizada + clave natural `(fuente, sala_familia, nro_resolucion)` + limpieza de los 55 `undefined` | Elimina ambigüedad en citas y grounding | Bajo |
| 4 | Separar `tipo_documento` y `rol_jurisprudencial`; normalizar `tipo_jurisprudencia` a un catálogo cerrado | Filtros y boosting fiables (priorizar fundadoras/moduladoras) | Bajo |
| 5 | Inferir `materia` nula desde `sala` (Civil/Penal/Social) y desde el árbol | Recupera 30 % del corpus para los filtros | Bajo |
| 6 | Conectar `arbol_tool` a `jurisprudencia_node` (navegar tema → fundadora → reiteradoras) | Usa la estructura ya curada | Medio |
| 7 | Guardar sólo los vínculos a hojas del árbol (o marcar `es_hoja`), índice HNSW en `tsj_arbol_nodos.embedding` | Menos ruido, consultas más rápidas | Bajo |
| 8 | Deduplicar/excluir chunks boilerplate (md5 repetido > N veces) | Mejor precisión BM25 | Bajo |
| 9 | Grounding: verificar cada "Art. N" citado contra `leyes_results` y listarlos todos | Coherencia de la sección de fuentes | Bajo |
| 10 | Corregir AGENTS.md (cifras reales de embeddings y de fichas: 52.987, no 36.504) | Documentación fiable | Trivial |

# Informe de Arquitectura — Sistema Multiagente de Asistencia Legal (Bolivia)

**Estado:** documento de trabajo, en evolución conforme avanza la inspección de fuentes.
**Nota:** este informe NO incluye el esquema de base de datos (tablas, columnas, tipos). Eso se define en una etapa posterior, una vez cerrada la arquitectura conceptual.

---

## 1. Resumen ejecutivo

El sistema conecta un caso o consulta legal con jurisprudencia y legislación boliviana relevante, usando un pipeline de recuperación híbrida (semántica + keyword) sobre una base propia curada, orquestado con LangGraph, con verificación obligatoria de que cada cita mostrada al usuario existe realmente en lo recuperado.

La decisión de fondo, validada con análisis de costo-efectividad, es **construir una base propia vectorizada** en vez de depender en vivo de los sistemas oficiales (Génesis/TSJ, TCP, Agroambiental) en cada consulta de usuario. Esta decisión se sostiene en dos ejes:

- **Efectividad:** solo una base propia permite búsqueda semántica de "casos similares", que es el caso de uso de mayor demanda identificado. Los buscadores oficiales operan por coincidencia de palabra clave/campo exacto, no por significado.
- **Costo:** vectorizar ~90K+ resoluciones cuesta del orden de **$5-12 USD una sola vez** (embeddings) más centavos de mantenimiento diario, y es más barato en cómputo por consulta que depender de llamadas en vivo a sistemas gubernamentales lentos e inconsistentes.

---

## 2. Objetivo y alcance del MVP

Construir un sistema de asistencia legal para abogados y estudiantes de derecho en Bolivia, que reduzca el tiempo de investigación jurídica manual conectando un caso con jurisprudencia y legislación relevante.

**Módulos incluidos desde v1:**
- Agente de Jurisprudencia
- Agente de Leyes
- Fan-out/fan-in de ambos, orquestado con LangGraph desde el día uno (no se pospone el framework, porque el roadmap ya tiene confirmado un Nivel 3 de complejidad — router condicional, Agente de Análisis con ciclo de refinamiento — que haría muy costoso reescribir la orquestación después).

**Fuera del MVP, pero en el roadmap:**
- Agente de Análisis de Casos (Nivel 3 — consume outputs de los dos anteriores, sin necesitar fuente de datos nueva).
- Agente de Doctrina (visión a futuro, requiere fuente de datos nueva: libros, artículos académicos).

---

## 3. Fuentes de datos: hallazgos por tribunal

Bolivia tiene tres jurisdicciones que producen jurisprudencia, con sistemas de publicación **completamente separados** entre sí — no hay solapamiento de contenido entre ellos como cuerpos de datos, aunque sí puede haber citación cruzada de una fuente dentro de un documento de otra.

### 3.1 TSJ (Tribunal Supremo de Justicia) — jurisdicción ordinaria

- **Sistema:** "Génesis" (`jurisprudencia.tsj.bo`), sistema interno propio del TSJ.
- **Volumen confirmado:** ~90,812 resoluciones, ~10-15 páginas en promedio (verificado como corpus exclusivo de TSJ — no incluye TCP ni Agroambiental, confirmado por dominio de origen y nomenclatura de IDs).
- **Nomenclatura de resolución:** prefijos `AS` (Auto Supremo), `S` (Sentencia), `RE`/`RA` (Resolución/Auto de Admisión). Ej: `AS/0033/2019`.
- **Estructura de ficha jurisprudencial (cuando existe):** Sala, N° AS/SE/RE, Máxima, Síntesis del caso, Extracto de la ratio decidendi, Descriptor, Restrictor, Precedente, Forma de resolución, Tipo de jurisprudencia (Fundadora / Moduladora / Reiteradora).
- **Relación ficha↔resolución: NO es 1:1, es 1:N.** Una misma resolución puede tener:
  - **0 fichas:** resoluciones antiguas (pre-2010), decretos, o trámites sin doctrina relevante.
  - **1 ficha:** el caso estándar.
  - **2+ fichas:** cuando un mismo Auto Supremo resuelve varios puntos de derecho distintos.
- **Estructura del texto completo:** varía en cantidad de secciones según época y complejidad:
  - **Básica (3 secciones):** VISTOS / CONSIDERANDO / POR TANTO — típica en resoluciones antiguas o de trámite.
  - **Moderna (5-8 secciones):** VISTOS / I. ANTECEDENTES / II. FUNDAMENTOS JURÍDICOS / III. DOCTRINA Y PRECEDENTES / IV. VALORACIÓN DEL CASO / POR TANTO / (opcional) VOTO DISIDENTE o ACLARATORIO — común desde 2013-2015.
  - **Mero trámite (1 sección):** narrativa directa, concluye de inmediato en POR TANTO.
  - Extensión real observada: desde ~2,500 caracteres (extinciones, ~1 página) hasta 60,000+ caracteres (casaciones de fondo, 20+ páginas).
- **Relaciones entre resoluciones del mismo expediente:** un Auto Supremo frecuentemente reproduce en su sección VISTOS un resumen de resoluciones previas del mismo expediente (Sentencia, Auto de Vista, Auto Complementario). Además, existen **Autos Complementarios/Aclaratorios**: resoluciones adicionales sobre el mismo expediente que corrigen u complementan un fallo previo (ej. pronunciarse sobre costas no resueltas). Esto genera solapamiento de contenido legítimo (no duplicado a eliminar, pero sí una relación que debe modelarse explícitamente para no tratarlos como doctrinas independientes).

### 3.2 TCP (Tribunal Constitucional Plurinacional) — jurisdicción constitucional

- **Sistema:** propio, dominio separado (`jurisprudencia.tcpbolivia.bo`), con su propio buscador jurisprudencial y "árbol de jurisprudencia" temático.
- **Volumen histórico de referencia:** el TCP ha emitido cerca de 15,000 Sentencias Constitucionales desde su creación (dato de contexto, no el volumen a scrapear necesariamente — falta confirmar cobertura total de fichas).
- **Nomenclatura de resolución:** prefijo `SCP` (Sentencia Constitucional Plurinacional), `SC` en años previos a 2012, `AC` (Auto Constitucional). Puede llevar sufijos de sala: `-L` (Sala Liquidadora Transitoria, conformada en 2012 para resolver el backlog de acciones tutelares ingresadas hasta el 31/12/2011), `-S1`/`-S2` (Sala Primera/Segunda).
- **Campos de ficha distintos a TSJ:** el buscador avanzado del TCP expone campos que TSJ no tiene: Titulación Jurisprudencial, Jurisprudencia indicativa, Línea Jurisprudencial, Estándar más alto, Extracto de Precedente, Voto Disidente (como texto buscable, no solo booleano). **No asumir que la ficha del TCP tiene la misma forma que la del TSJ.**
- **Hallazgo de calidad de datos (verificado con muestra real):** el JSON obtenido vía scraping de una ficha TCP presenta un bug de estructura: el campo `title` de una sección contiene el cuerpo completo del extracto de doctrina (miles de palabras), mientras que `content` solo trae metadata residual mezclada con texto de navegación de interfaz ("Ver resolución", "Versión para impresión", "Click aquí", "Volver a búsqueda inicial"). **Esto debe corregirse en el parser antes de escalar el scraping de TCP** — de lo contrario se indexa ruido de UI como si fuera contenido jurídico.
- **Tamaño de campo:** un solo campo de ficha (ej. "Extracto de jurisprudencia indicativa") puede tener ~7,000-8,000 palabras — mucho más extenso que una Máxima o Síntesis típica de TSJ. Requiere sub-chunking por subsección numerada (el propio texto trae numeración jerárquica tipo `III.6`, `III.6.1`, `III.7`, útil como separador natural).

### 3.3 Tribunal Agroambiental — jurisdicción agraria/ambiental

- **Estado:** pendiente de inspección. No se ha confirmado su dominio, nomenclatura de resolución, ni estructura de ficha.
- **Acción pendiente:** repetir el mismo ejercicio de inspección (DevTools → Network) que se hizo con Génesis y con TCP, antes de comprometer tiempo de desarrollo en esta fuente.
- **Prioridad:** tercera en la secuencia de implementación, después de TSJ y TCP, por menor volumen esperado y menor información confirmada hasta ahora.

---

## 4. Arquitectura general del grafo (LangGraph)

Patrón: **fan-out / fan-in** — agentes en paralelo + sintetizador + verificación de grounding.

```
                    Consulta del usuario
                            │
                            ▼
                    ┌───────────────┐
                    │    Router      │  (edge condicional)
                    └───────┬───────┘
              ┌─────────────┼─────────────┐
              ▼             ▼             ▼
      ┌───────────┐   ┌───────────┐  (ambos en paralelo
      │Jurispruden│   │   Leyes    │   si el router decide
      │cia_node   │   │   node     │   "ambos")
      └─────┬─────┘   └─────┬─────┘
            └───────┬───────┘
                    ▼
            ┌───────────────┐
            │  Sintesis_node │
            └───────┬───────┘
                    ▼
            ┌───────────────────┐
            │ Grounding_check_node│
            └───────┬───────────┘
                    ▼
              Respuesta final al usuario
                    │
     ╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌┴╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌ (futuro, Nivel 3)
     ╎   Sintesis_node → Analisis_node          ╎
     ╎         │                                ╎
     ╎         ▼                                ╎
     ╎   ¿hay vacío de información?              ╎
     ╎    │ sí → vuelve a Jurisprudencia_node    ╎
     ╎    │      con query refinada (CICLO)      ╎
     ╎    │ no → sigue a Respuesta final          ╎
     ╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌
```

**Por qué en paralelo:** jurisprudencia y leyes son búsquedas independientes entre sí. Lanzarlas simultáneamente hace que el tiempo total de respuesta sea el del agente más lento, no la suma de ambos.

**Manejo de fallos:** si un nodo falla o excede timeout, el grafo continúa con lo que sí obtuvo el otro (degradación parcial, nunca caída total). Reintentos con backoff a nivel de nodo para llamadas a scraping/búsqueda en vivo. Logging de fallos por nodo con trazabilidad vía LangSmith.

---

## 5. Explicación de cada nodo

### 5.1 `router` (edge condicional, no un nodo de negocio)

Función de decisión pura: reglas/keywords primero, LLM solo si las reglas no alcanzan. No amerita gastar una llamada completa de LLM para decidir entre 3 opciones fijas.

- **Input:** consulta del usuario.
- **Output:** `"jurisprudencia"` | `"leyes"` | `"ambos"`.

### 5.2 `jurisprudencia_node`

Agente con tool calling (SDK Anthropic). Su herramienta (`buscar_jurisprudencia(query)`) ejecuta la **búsqueda híbrida** descrita en la sección 8 sobre la base propia de jurisprudencia.

- **Output al estado compartido:** fichas jurisprudenciales recuperadas, con ID, fuente (TSJ/TCP/Agroambiental), y texto original completo.

### 5.3 `leyes_node`

Agente con tool calling. Su herramienta (`buscar_articulo(query)`) hace búsqueda híbrida sobre la base propia de legislación; solo recurre a búsqueda web en vivo (lexivox/Gaceta Oficial) como fallback cuando el artículo no está indexado aún o para verificar reformas muy recientes.

- **Output al estado compartido:** artículos recuperados, con ley, código, título, fecha de vigencia.

### 5.4 `sintesis_node`

**Nodo de generación, no un agente.** Una sola llamada al LLM, sin tool calling ni iteración.

- **Input:** únicamente los resultados ya recuperados por los nodos anteriores.
- **Función:** redactar la respuesta final citando IDs de jurisprudencia/artículos.
- **Restricción de diseño deliberada:** no tiene acceso a herramientas de búsqueda propias. Esto es clave para que el chequeo de grounding posterior sea confiable — si el sintetizador pudiera buscar por su cuenta, el grounding_check_node no podría verificar contra un conjunto cerrado y conocido de fuentes.

### 5.5 `grounding_check_node`

Función Python pura, sin LLM. Corre **siempre**, sin excepción, antes de que cualquier respuesta llegue al usuario.

1. Verifica que cada cita del texto del sintetizador exista en los IDs efectivamente recuperados en esa consulta (nunca contra lo que el LLM "recuerde" de su entrenamiento).
2. Adjunta a cada cita el link directo al documento fuente oficial, para que el usuario pueda verificar por su cuenta.
3. Descarta del texto final cualquier cita que no se pueda verificar contra lo recuperado.

**Por qué es obligatorio y no un extra:** estudios de Stanford muestran que incluso herramientas legales con RAG (LexisNexis, Thomson Reuters) alucinan entre 17% y 33% de las veces. El error más peligroso no es la cita inventada obvia, sino el *name/cite mismatch* — una cita real que existe, pero atribuida al fallo o ley equivocada. Este riesgo no desaparece solo por tener RAG bien implementado; requiere verificación activa.

### 5.6 `analisis_node` (futuro — Nivel 3, no en el MVP)

Agente que consume los outputs de `jurisprudencia_node` y `leyes_node` — no requiere fuente de datos nueva. Evalúa fortalezas, riesgos y precedentes favorables/desfavorables del caso.

- **Edge condicional de salida:** si detecta un vacío de información, vuelve a `jurisprudencia_node` con una query refinada (ciclo). Si no, continúa a la respuesta final.
- Es el módulo de menor costo de implementación después de tener Jurisprudencia + Leyes funcionando, porque no depende de scraping ni de una base nueva. Se prioriza sobre un futuro Agente de Doctrina por esta razón.

---

## 6. Pipeline de ingesta y almacenamiento por capas

No se guarda un solo formato — se usan **dos capas con propósitos distintos**, siguiendo el patrón estándar de datos crudos vs. datos curados:

```
Génesis / TCP / Agroambiental (scraping)
        │
        ▼
┌─────────────────────────┐
│  CAPA 1 — JSON crudo      │  Exactamente lo que devuelve el endpoint,
│  (fuente de verdad,       │  sin parsear ni limpiar. Comprimido (gzip),
│   inmutable)               │  en almacenamiento de objetos, NO en Postgres.
└─────────────┬─────────────┘
              ▼
┌─────────────────────────┐
│  CAPA 2 — Markdown curado │  HTML → Markdown, con headers de sección
│  (derivado, regenerable)  │  (# VISTOS, ## I. ANTECEDENTES...) para que
│                            │  el parser de secciones sea un simple split
│                            │  por header, no un regex frágil sobre HTML.
└─────────────┬─────────────┘
              ▼
┌─────────────────────────┐
│  CAPA 3 — Chunks + embed. │  Derivados del Markdown. Van a pgvector.
└─────────────────────────┘
```

**Por qué esta separación importa:** ya se identificó un bug real de parseo en una ficha de TCP (título/contenido invertidos, ruido de navegación mezclado). Si solo se guardara la versión ya parseada, corregir ese bug obligaría a re-scrapear todo el sitio — lento e inconsistente por naturaleza. Con el JSON crudo intacto en la Capa 1, se corrige el parser y se **reprocesa localmente sin volver a tocar la red**.

**Por qué no PDF:** no aporta nada al pipeline de RAG (overhead de renderizado sin beneficio), es más difícil de re-procesar que texto/JSON, y el caso de uso que normalmente justificaría un PDF (mostrar el "documento oficial") ya está resuelto mostrando siempre el link directo a la fuente.

**Actualización:** scraping inicial en batch (procesamiento paralelo), luego cron diario para detectar fallos nuevos por fecha de publicación. Deduplicación por número de resolución (hash) para evitar duplicados exactos — distinto del problema de contenido *parcialmente* repetido entre resoluciones relacionadas (Auto Complementario/Aclaratorio), que se resuelve modelando la relación entre ellas, no eliminando texto.

---

## 7. Estrategia de chunking

No hay una regla única de chunking para todo el corpus — varía según el tipo de fuente y de campo:

- **Regla base (TSJ, campos cortos):** un chunk por campo estructurado de la ficha (Máxima, Síntesis del caso, Ratio Decidendi, Precedente) — no bloques arbitrarios de tokens. Esto preserva el significado completo de cada campo y facilita atribuir la cita al campo exacto.
- **Campos largos (ej. TCP "Jurisprudencia indicativa", que puede superar 7,000 palabras):** sub-chunking por subsección numerada cuando el texto ya trae su propia jerarquía (`III.6`, `III.6.1`...). Un chunk único de ese tamaño diluye la señal semántica del embedding y perjudica la precisión de recuperación.
- **Resoluciones sin ficha (0 fichas — antiguas, decretos, trámites):** no se les fuerza una ficha sintética generada por LLM (reintroduce riesgo de alucinación). Se opta por excluirlas del índice de "jurisprudencia relevante" del MVP, o guardarlas con chunking de respaldo por sección de texto plano (VISTOS/CONSIDERANDO/POR TANTO), según el volumen real que representen.
- **Secciones puramente narrativas de trámite** (resúmenes de fojas y fechas dentro de VISTOS) se excluyen del chunking semántico — no aportan valor de búsqueda y son la parte que más se repite entre documentos relacionados del mismo expediente, lo cual puede confundir la atribución de citas si se indexan.
- **Legislación (Agente de Leyes):** un chunk = un artículo completo, con metadata de ley, código, título y fecha de vigencia — permite retrieval preciso por artículo específico.

---

## 8. Búsqueda híbrida: BM25 + embeddings

### 8.1 Qué es BM25

BM25 (*Best Matching 25*) es un algoritmo clásico de recuperación de información basado en **coincidencia de palabras/términos exactos**, ponderado por frecuencia. A diferencia de la búsqueda semántica, BM25 no "entiende" significado — cuenta cuántas veces aparecen los términos de la consulta en cada documento, ajustado por qué tan raros son esos términos en el corpus completo (un término poco común, como "usucapión", pesa más que uno común, como "derecho") y por la longitud del documento. Es el mismo principio detrás de motores de búsqueda de texto tradicionales.

**Por qué sigue siendo necesario aunque haya embeddings:** BM25 es superior para términos técnicos exactos — números de artículo, nombres de leyes específicas ("Ley 439"), números de expediente, siglas. La búsqueda semántica puede "perder" estos términos exactos porque los embeddings capturan significado general, no coincidencia literal de tokens raros.

### 8.2 Qué es la búsqueda vectorial/semántica

Convierte tanto la consulta como cada chunk de texto en un vector numérico (embedding) que representa su significado en un espacio matemático. Documentos con significado similar quedan geométricamente cerca en ese espacio, aunque usen palabras completamente distintas. Es lo que permite que "mi cliente perdió el trabajo sin aviso" encuentre jurisprudencia sobre "retiro intempestivo" sin compartir ninguna palabra literal.

### 8.3 Por qué combinarlas en paralelo, no en secuencia

Un enfoque incorrecto (sugerido en algún momento) es: el LLM razona qué palabras clave usar → filtra por esas palabras → **solo dentro de ese subconjunto ya filtrado** corre la búsqueda vectorial. Esto tiene un defecto estructural: si el filtro de keywords descarta un documento antes de la etapa vectorial, ese documento nunca tiene oportunidad de ser encontrado por significado — exactamente lo opuesto al objetivo central del sistema. Además, a la escala del corpus (~700K chunks estimados), correr la búsqueda vectorial sobre el corpus completo es del orden de milisegundos con pgvector — no hay ninguna razón de rendimiento para prefiltrar antes.

El enfoque correcto es que **BM25 y búsqueda vectorial corran en paralelo sobre el mismo conjunto**, sin que uno bloquee o filtre al otro, y luego se combinen sus resultados (ver 8.4).

**Excepción válida de filtrado previo:** filtrar por **metadata categórica exacta** (Sala, Descriptor, rango de fechas, tribunal) antes de la etapa híbrida sí es seguro, porque no depende de adivinar sinónimos — un documento pertenece o no a una categoría, sin ambigüedad.

### 8.4 Reciprocal Rank Fusion (RRF)

Método estándar (usado en Elasticsearch, Weaviate, Azure AI Search) para combinar los rankings de BM25 y búsqueda vectorial, que no son directamente comparables entre sí (un score de similitud coseno y un score de BM25 no están en la misma escala). RRF combina la **posición** de cada documento en ambos rankings, no el score crudo, dando como resultado una lista fusionada que rescata tanto coincidencias exactas de término (vía BM25) como coincidencias de significado (vía embeddings).

```
Consulta del usuario
        │
        ▼
(Opcional) Filtro por metadata estructurada — Sala/Descriptor/fecha
        │
        ├──────────────┬──────────────┐
        ▼              ▼
   Búsqueda BM25   Búsqueda vectorial     ← EN PARALELO
        │              │
        └──────┬───────┘
               ▼
     Fusión de rankings (RRF)
               │
               ▼
     Top-K resultados → sintesis_node
```

---

## 9. Mitigación de alucinaciones

Ver sección 5.5 (`grounding_check_node`) para el mecanismo. Principios de diseño que lo sostienen:

- Toda cita mostrada al usuario incluye su ID y un link directo al documento fuente oficial.
- Ninguna cita se muestra sin verificación programática contra lo efectivamente recuperado en esa consulta específica.
- El `sintesis_node` no tiene acceso a herramientas de búsqueda propias — su única entrada es lo ya recuperado por los nodos previos, para que el universo de citas verificables sea cerrado y conocido.

---

## 10. Stack tecnológico

| Capa | Componente | Elección |
|---|---|---|
| Ingesta/scraping | Cliente HTTP | `httpx` (async) — interceptar requests de cada sistema |
| | Fallback JS | `Playwright`, solo si el sitio depende de renderizado JS |
| | Parsing | `BeautifulSoup4` + `lxml` para HTML → Markdown |
| | Scheduling | `cron` + script Python, o `APScheduler` |
| | Concurrencia batch | `asyncio` con semáforo |
| Almacenamiento crudo | Objeto/blob | Almacenamiento de objetos (S3-compatible), comprimido gzip |
| Embeddings/vectores | DB vectorial | `pgvector` sobre Postgres |
| | Búsqueda por keyword | BM25 (`pg_search`/`paradedb`) |
| | Modelo de embeddings | `voyage-law-2` (evaluar también la nueva serie `voyage-4`, con mejoras reportadas sobre `text-embedding-3-large`) |
| | Acceso a datos | `SQLAlchemy` (async) + `asyncpg` |
| Orquestación | Framework de grafo | LangGraph (`StateGraph`) |
| | LLM para agentes y síntesis | Claude Sonnet vía API Anthropic |
| | Observabilidad | LangSmith (tracing de nodos, tiempos, decisiones del router) |
| Backend/API | Framework | `FastAPI` |
| | Streaming | SSE (`sse-starlette`) o WebSockets |
| Frontend | Framework | Next.js (React) o HTML+JS simple con Tailwind para validar rápido |
| Infraestructura | Postgres + pgvector | Supabase (gestionado) o self-hosted (Hetzner/DigitalOcean) |

**Explícitamente fuera del MVP:** Qdrant (hasta millones de vectores), MCP (hasta tener un segundo cliente externo real), Celery/Redis (solo si `asyncio` puro no alcanza), Kubernetes (innecesario a esta escala).

---

## 11. Análisis de costos (vectorización vs. depender solo de APIs en vivo)

| Ítem | Estimado |
|---|---|
| Embedding del corpus completo (~90K resoluciones, ~400-700K chunks, ~91M tokens estimados) | ~$5 (con free tier de 50M tokens de voyage-law-2) a ~$12 sin free tier — costo único |
| Actualización diaria (cron, ~20-50 fallos nuevos/día) | Fracciones de centavo por día |
| Almacenamiento (vectores + texto original) | ~6-8 GB — cómodo en tier básico de Supabase o VPS de $10-20/mes |
| Costo marginal por consulta de usuario (embedding query + búsqueda pgvector) | Insignificante — milisegundos de cómputo ya pagado en la instancia de Postgres |
| Búsqueda vectorial sobre ~700K vectores (pgvector, `ivfflat`/`HNSW`) | Milisegundos de un solo dígito a bajos dos dígitos — muy por debajo del punto donde el rendimiento es una preocupación |

**Conclusión:** vectorizar es más barato Y más efectivo que depender de llamadas en vivo a los sistemas oficiales en cada consulta — no hay trade-off real entre las dos dimensiones a esta escala de corpus.

---

## 12. Por qué no alcanza con solo búsqueda web o solo API en vivo

- **Búsqueda web genérica (ej. un LLM con web search):** los sitios de Génesis y TCP operan mayormente sobre formularios de búsqueda (POST), no páginas estáticas indexables — gran parte del contenido no es rastreable por buscadores genéricos. Tampoco permite filtrado estructurado (Sala + Descriptor + fecha), y el riesgo de grounding es peor, no mejor, porque puede traer contenido de terceros (blogs, agregadores) citando mal una sentencia.
- **Solo API en vivo de los tribunales (sin vectorizar):** funciona razonablemente para consultas ya específicas y estructuradas (ej. "dame el AS/0033/2019"), pero no resuelve el caso de uso central del proyecto — encontrar jurisprudencia por similitud de significado cuando el usuario describe el caso con palabras distintas a las de la sentencia. Además hereda la lentitud/inconsistencia de los sistemas gubernamentales en cada consulta, y una caída del sistema oficial tumba el producto completo (sin degradación posible).
- **La ventaja de vectorizar no es automática — depende de la ejecución.** Un sistema vectorizado con chunking descuidado, embeddings mediocres o grounding débil puede terminar siendo peor que un competidor con solo API en vivo pero bien ejecutado. La arquitectura habilita la ventaja; no la garantiza.

---

## 13. Roadmap de implementación

1. Inspeccionar y confirmar estructura de datos del Tribunal Agroambiental (pendiente — mismo ejercicio ya hecho con Génesis y TCP).
2. Scraping inicial de TSJ (Génesis) + corrección de parser (aplicando lo aprendido del bug de TCP como caso de prueba antes de escalar).
3. Ingesta a Capa 1 (JSON crudo) → Capa 2 (Markdown curado) → Capa 3 (chunks + embeddings en pgvector).
4. `jurisprudencia_node` con tool calling directo (validar solo, sin LangGraph aún) usando búsqueda híbrida BM25 + vectorial con RRF.
5. Agregar `leyes_node` + primer `StateGraph` completo: router → fan-out → síntesis → grounding.
6. Interfaz de chat simple (web) para validar con usuarios reales.
7. Integrar LangSmith para trazabilidad del grafo.
8. Repetir el pipeline de ingesta para TCP (con el parser corregido) y luego Agroambiental.
9. Evaluar agregar `analisis_node` con su ciclo condicional (Nivel 3), según feedback real de usuarios.

---

## 14. Riesgos identificados

- **Calidad y cobertura de la base de jurisprudencia** determina la mayor parte de la utilidad percibida — más que cualquier decisión de arquitectura.
- **Scraping de sitios gubernamentales bolivianos:** lento, inconsistente, con caídas frecuentes. Requiere logging de fallos y reintentos desde el diseño inicial.
- **Alucinación de citas (*name/cite mismatch*):** no desaparece solo por tener RAG bien implementado — requiere verificación activa (`grounding_check_node`), no solo confiar en el grounding del RAG.
- **Endpoints no oficiales (reverse-engineered):** el riesgo de bloqueo de IP o cambio silencioso de esquema es real si se abusa del endpoint en producción; se mitiga usándolo solo para scraping batch/cron controlado, nunca en el camino síncrono de una consulta de usuario.
- **Heterogeneidad de esquema entre tribunales:** TCP ya demostró tener campos de ficha y tipos de contenido distintos a TSJ. Diseñar el esquema de datos como si las tres fuentes fueran idénticas obligaría a una migración dolorosa más adelante (de ahí la recomendación, pendiente de debate, de un esquema extensible por tipo de ficha en vez de columnas fijas).
- **Costo de lanzar siempre todos los agentes en paralelo:** al sumar más módulos (doctrina, análisis), evaluar si conviene un router liviano que decida qué agentes son relevantes por consulta, en vez de lanzar todos siempre.

---

## 15. Pendiente para la siguiente etapa

- Diseño del esquema de base de datos (tablas, relaciones, tipos) — **deliberadamente fuera de este informe**, a debatir por separado.
- Inspección completa del sistema del Tribunal Agroambiental.
- Corrección concreta del parser HTML→Markdown de TCP (bug de título/contenido invertido).
- Definición del umbral exacto de tamaño de campo que dispara el sub-chunking por subsección.
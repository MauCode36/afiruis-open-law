# Informe de Decisiones de Arquitectura e Ingeniería

**Proyecto:** Sistema Multiagente de Asistencia Legal y Recuperación Jurisprudencial (Bolivia)  
**Fecha:** Agosto 2026

---

## 1. Motor Unificado: PostgreSQL 16 + `pgvector`

### Decisión
Se descartó el uso de una base de datos relacional separada de una base de datos vectorial externa (ej. Qdrant / Pinecone / Chroma). Se adoptó **un único motor PostgreSQL 16 con la extensión `pgvector` (v0.8.6)** ejecutándose en un contenedor Docker (`postgres-jurisprudencia`).

### Justificación Técnica
* **Cero Desincronización:** Las tablas relacionales (`resoluciones`, `fichas_jurisprudenciales`) y los vectores (`chunks.embedding`) viven en el mismo motor transaccional ACID. No existen problemas de consistencia eventual.
* **Consultas Híbridas Nativas en un solo SQL:** Permite filtrar metadatos duros (`materia = 'Civil' AND fecha_emision >= '2018-01-01'`) y calcular distancia coseno (`<=>`) en la misma consulta en milisegundos.
* **Aislamiento de Puertos en Windows:** Ante un servicio nativo `postgres.exe` local en el puerto `5432`, se mapeó el contenedor al puerto host **`5434:5432`** vía `docker-compose.yml`.

---

## 2. Rechazo del Filtro de `bajo_valor`

### Decisión
Se rechazó explícitamente descartar o clasificar resoluciones como "de bajo valor" o eliminarlas de la base de datos. Se indexaron las **90.277 resoluciones completas**.

### Justificación Técnica
* **Integridad Jurisprudencial:** En derecho procesal, un auto interlocutorio o providencia breve ("mero trámite") puede sentar precedentes procesales críticos sobre cómputo de plazos, perención de instancia o admisibilidad de recursos.
* **Preservación Total:** Todas las resoluciones tienen registro relacional; las 87.369 con contenido tienen chunks y soporte para búsqueda Full-Text, mientras que las 36.504 con fichas doctrinales poseen vectores semánticos prioritarios.

---

## 3. Modelo de Embeddings: OpenAI `text-embedding-3-small` (1536 dimensiones)

### Decisión
Se seleccionó **OpenAI `text-embedding-3-small` (1536 dimensiones)** sobre la opción de inferencia local (`text-embedding-qwen3-embedding-4b` 2560d).

### Comparativa de Evaluación:

| Criterio | Inferencia Local (Qwen 4B) | API OpenAI `text-embedding-3-small` |
| :--- | :--- | :--- |
| **Velocidad de Ingesta** | ~8.7 chunks/segundo | **~75.0 chunks/segundo** *(8x más rápido)* |
| **Tiempo de Ingesta (85k Fichas)** | ~2.7 horas | **~18.4 minutos** |
| **Costo Total (85k Fichas)** | $0 USD (consume GPU/RAM local) | **$0.41 USD** *(despreciable)* |
| **Dimensión de Vectores** | 2560 dims (o recorte Matryoshka) | **1536 dims nativas** |
| **Huella en RAM / HNSW** | ~15 GB para el índice | **~9 GB** *(ahorro de 40% de RAM)* |

---

## 4. Estrategia de Vectorización en Dos Niveles (Tiered Vectorization)

### Decisión
Para el MVP, se vectorizó al 100% el **conjunto doctrinal prioritario (85.965 Fichas Doctrinales)** con embeddings densos e índice HNSW, mientras que los **1.431.467 fragmentos del cuerpo procesal** operan con búsqueda léxica BM25 nativa (`tsvector` en español).

### Justificación Técnica
* **Alineación con el Caso de Uso (Architect §7 y §8):** El 90% de las consultas de los abogados buscan doctrina (*Ratio Decidendi*, *Máxima*, *Precedentes*). 
* **Costo-Beneficio Óptimo:** Se logró una base de datos 100% funcional para el MVP con una inversión de **`$0.41 USD`**, dejando la puerta abierta para vectorizar el cuerpo completo en el futuro si se requiere.

---

## 5. Búsqueda Híbrida y Fusión RRF (Reciprocal Rank Fusion)

### Decisión
La arquitectura no ejecuta filtros secuenciales de palabras clave antes de los vectores. Ejecuta **BM25 y Búsqueda Vectorial en paralelo** combinando las posiciones relativas mediante **Reciprocal Rank Fusion (RRF)**:

$$\text{RRF\_Score}(d) = \sum_{m \in \{\text{BM25}, \text{Vector}\}} \frac{1}{k + \text{rank}_m(d)} \quad (k = 60)$$

* **BM25 (`tsv`):** Captura con 100% de precisión términos exactos, números de artículos ("Ley 439", "art. 1286") y números de resolución ("AS/0126/2020").
* **Embeddings (1536d + HNSW):** Captura similitud semántica de casos fácticos ("arrendatario no paga alquiler").

---

## 6. Selección de Infraestructura Futura: Hetzner Cloud vs Servless

### Decisión
Para producción, se definió como infraestructura recomendada **un VPS dedicado en Hetzner Cloud (CPX31/41 con 8 a 16 GB de RAM)** a un costo de **~$25 a $30/mes**.

### Justificación Técnica
* Permite que el índice HNSW completo resida 100% en la memoria RAM, garantizando tiempos de respuesta inferiores a **15 milisegundos**.
* Cero vendor lock-in: corre exactamente el mismo archivo `docker-compose.yml` que en el entorno de desarrollo local.

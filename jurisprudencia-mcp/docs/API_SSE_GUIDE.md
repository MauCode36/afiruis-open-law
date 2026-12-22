# 🌐 Guía de la API REST y Streaming SSE de AFIRUIS

Esta guía describe cómo utilizar la API en **FastAPI** y el motor de **Server-Sent Events (SSE)** en tiempo real del sistema multiagente **AFIRUIS**.

---

## 🚀 1. Cómo Iniciar el Servidor de la API

Para levantar el servidor web local:

```bash
python scripts/run_api.py
```

O usando `uvicorn` directamente:

```bash
uvicorn src.api.app:app --host 0.0.0.0 --port 8000 --reload
```

Una vez iniciado, tendrás acceso a:
- 🖥️ **Interfaz Web Interactiva (SSE en vivo):** [http://localhost:8000](http://localhost:8000)
- 📖 **Documentación Swagger / OpenAPI:** [http://localhost:8000/docs](http://localhost:8000/docs)
- 📚 **Documentación ReDoc:** [http://localhost:8000/redoc](http://localhost:8000/redoc)

---

## 📡 2. Especificación de Endpoints

### Resumen de Endpoints:

| Método | Endpoint | Tipo | Descripción |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/chat/stream` | **SSE Stream** | Streaming en vivo del flujo del grafo, estados de nodos, datos intermedios y dictamen final. |
| `GET` | `/api/v1/chat/stream` | **SSE Stream** | Conexión SSE directa vía query params (compatible con `EventSource` nativo de navegador). |
| `POST` | `/api/v1/chat` | **JSON Síncrono** | Retorna la respuesta completa consolidada de AFIRUIS en un solo JSON. |
| `GET` | `/api/v1/jurisprudencia/contenido/{id_o_as}` | **JSON** | Extrae el contenido íntegro y el fragmento `html_part` normalizado (o texto plano estructurado) de una resolución por ID o número de Auto Supremo. |
| `POST` | `/api/v1/jurisprudencia/contenido` | **JSON** | Extrae el contenido íntegro de la jurisprudencia vía POST. |
| `GET` | `/api/v1/jurisprudencia/render/{id_o_as}` | **HTML (Vista Web)** | Renderiza una vista web estilizada completa de la resolución judicial (con encabezado, fichas doctrinales, cuerpo íntegro y soporte para impresión). |
| `POST` | `/api/v1/jurisprudencia/search` | **JSON** | Búsqueda directa híbrida (HNSW 1536d + BM25 RRF) en PostgreSQL. |
| `POST` | `/api/v1/leyes/search` | **JSON** | Búsqueda directa de normativa y códigos en Lexivox. |
| `GET` | `/api/v1/health` | **JSON** | Chequeo de salud del servicio, conexión a PostgreSQL y nodos registrados. |

---

## 🏛️ 3. Extracción y Renderizado de Jurisprudencia

### A. Extraer Fragmento HTML / Texto Plano (`GET /api/v1/jurisprudencia/contenido/{identificador}`):

Puedes enviar un **ID numérico** (ej. `1`, `32424`, `59343`) o un **número de Auto Supremo** (ej. `AS/0001/2012`, `AS/0097/2020` codificado en URL).

**Respuesta JSON:**
```json
{
  "id": 1,
  "id_origen": 1,
  "resolucion_db_id": 1,
  "nro_resolucion": "AS/0001/2012",
  "tipo_resolucion": "Auto Supremo",
  "fecha_emision": "24/01/2012",
  "sala": "Sala Civil 1",
  "materia": "Civil",
  "departamento": "Santa Cruz",
  "forma_resolucion": "Declara Ilegal",
  "magistrado": "Norka Natalia Mercado Guzmán",
  "tiene_html": false,
  "contenido_tipo": "plain",
  "html_part": "<h3 class=\"judicial-heading...\">VISTOS</h3><p class=\"judicial-paragraph...\">El recurso de compulsa...</p>",
  "plain_text": "S A L A C I V I L ...",
  "markdown": "---\nid: 1\nresolucion: \"AS/0001/2012\"...\n",
  "num_fichas": 2,
  "fichas": [
    {
      "numero_ficha": 1,
      "descriptor": "Derecho Civil / Derecho Procesal Civil / Recursos",
      "restrictor": "Resoluciones en ejecución provisional de Sentencia",
      "tipo_jurisprudencia": "Integradora",
      "ratio_decidendi": null,
      "maxima": null
    }
  ],
  "link_oficial": "https://jurisprudencia.tsj.bo/resolucion/1"
}
```

### B. Vista Web Renderizada Directa (`GET /api/v1/jurisprudencia/render/{identificador}`):
Retorna una página HTML completa lista para embeber en un `<iframe>`, modal o nueva pestaña con diseño responsivo, soporte de modo oscuro/claro y botón para impresión judicial.


---

## 🔄 3. Protocolo de Eventos SSE (`/api/v1/chat/stream`)

Cuando te conectas al endpoint de streaming, el servidor emite una secuencia de eventos estructurados que reflejan el ciclo de vida del procesamiento:

### Tipos de Eventos:

1. **`event: session`**
   - Emite el ID de sesión asignado y la consulta inicial.
   - `{"session_id": "session_abc123", "query": "...", "materia": "Civil", "timestamp": 1787985820.1}`

2. **`event: status`**
   - Notifica qué nodo del grafo ha iniciado o cambiado de estado.
   - `{"node": "context_node", "message": "🧠 Analizando memoria histórica y contextualizando consulta...", "timestamp": ...}`
   - `{"node": "router_node", "message": "🚦 Enrutando consulta jurídica..."}`
   - `{"node": "jurisprudencia_node", "message": "🔎 Consultando precedentes del TSJ en PostgreSQL..."}`
   - `{"node": "estructuracion_jurisprudencia", "message": "⚙️ Descomponiendo dogmáticamente fallos (Ratio Decidendi / Tesis)..."}`
   - `{"node": "leyes_node", "message": "📜 Buscando y extrayendo legislación vigente en Lexivox..."}`
   - `{"node": "sintesis_node", "message": "✍️ Redactando dictamen jurídico estructurado..."}`
   - `{"node": "grounding_check_node", "message": "🔍 Auditando citas y fuentes oficiales (Grounding Check)..."}`

3. **`event: context`**
   - Emite la consulta contextualizada y reformulada con memoria multi-turno.
   - `{"original_query": "¿cuál es el plazo?", "contextualized_query": "¿Cuál es el plazo del contrato de anticresis en Bolivia?"}`

4. **`event: routing`**
   - Informa los nodos seleccionados por el router.
   - `{"selected_nodes": ["jurisprudencia_node", "leyes_node"]}`

5. **`event: data`**
   - Envía los datos recuperados en tiempo real:
     - `type: "jurisprudencia"` (Precedentes brutos del TSJ en PostgreSQL)
     - `type: "analisis_estructurado"` (Análisis dogmático pormenorizado `AnalisisFallo` con Ratio Decidendi, Tesis y Problema Jurídico)
     - `type: "leyes"` (Artículos y leyes recuperados en Lexivox)

6. **`event: token`**
   - **Streaming progresivo token a token (palabra por palabra)** a medida que el LLM genera el dictamen o respuesta conversacional.
   - `{"token": "Requisitos ", "node": "sintesis_node"}`

7. **`event: grounding`**
   - Resultado de la auditoría determinística de citas y enlaces oficiales.
   - `{"grounding_passed": true, "verified_citations": [{"cita": "AS/0355/2020", "estado": "VERIFICADA", "link": "https://..."}]}`

8. **`event: done`**
   - Estado final consolidado con el dictamen Markdown, tiempo de ejecución y métricas.

9. **`event: error`**
   - Emitido si ocurre alguna excepción no controlada.


---

## 💻 4. Ejemplos de Integración

### A. JavaScript / Frontend (Fetch con ReadableStream para POST SSE):

```javascript
async function consultarAFIRUIS(pregunta, sessionId = null, materia = null) {
    const response = await fetch('http://localhost:8000/api/v1/chat/stream', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            query: pregunta,
            session_id: sessionId,
            materia: materia
        })
    });

    const reader = response.body.getReader();
    const decoder = new TextDecoder('utf-8');
    let buffer = '';

    while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const events = buffer.split('\n\n');
        buffer = events.pop();

        for (const eventBlock of events) {
            if (!eventBlock.trim()) continue;
            let eventType = 'message';
            let eventData = '';
            
            for (const line of eventBlock.split('\n')) {
                if (line.startsWith('event: ')) eventType = line.substring(7).trim();
                else if (line.startsWith('data: ')) eventData = line.substring(6).trim();
            }

            const data = JSON.parse(eventData);
            console.log(`[${eventType}]`, data);

            if (eventType === 'status') {
                console.log("Estado:", data.message);
            } else if (eventType === 'done') {
                console.log("Dictamen Final:\n", data.final_answer);
            }
        }
    }
}
```

### B. JavaScript con `EventSource` (GET):

```javascript
const query = encodeURIComponent("Requisitos de la anticresis");
const eventSource = new EventSource(`http://localhost:8000/api/v1/chat/stream?query=${query}&materia=Civil`);

eventSource.addEventListener('status', (e) => {
    const data = JSON.parse(e.data);
    console.log("Paso actual:", data.message);
});

eventSource.addEventListener('done', (e) => {
    const data = JSON.parse(e.data);
    console.log("Dictamen:", data.final_answer);
    eventSource.close();
});
```

### C. cURL:

```bash
# Streaming SSE (POST)
curl -N -X POST "http://localhost:8000/api/v1/chat/stream" \
     -H "Content-Type: application/json" \
     -d '{"query": "Requisitos de validez de la anticresis", "materia": "Civil"}'

# JSON Síncrono (POST)
curl -X POST "http://localhost:8000/api/v1/chat" \
     -H "Content-Type: application/json" \
     -d '{"query": "Hola, ¿cómo puedes ayudarme?"}'
```

### D. Python con `httpx`:

```python
import httpx
import json

async def stream_query():
    async with httpx.AsyncClient() as client:
        async with client.stream(
            "POST",
            "http://localhost:8000/api/v1/chat/stream",
            json={"query": "Requisitos de la anticresis", "materia": "Civil"}
        ) as response:
            async for line in response.aiter_lines():
                if line.startswith("event:"):
                    print("\n" + line)
                elif line.startswith("data:"):
                    print(line[:100] + "...")

# asyncio.run(stream_query())
```

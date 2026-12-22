# Reporte de Análisis Exhaustivo: Corpus de 90.277 Jurisprudencias (TSJ Bolivia)

**Fecha de Censo:** Agosto 2026  
**Fuente:** Sistema Génesis — Tribunal Supremo de Justicia de Bolivia (`jurisprudencia.tsj.bo`)  
**Volumen Total:** 90.277 resoluciones (100% descargadas en JSON crudo y convertidas a Markdown estructurado)

---

## 1. Resumen Ejecutivo del Corpus

El corpus representa la totalidad histórica de resoluciones emitidas por las distintas salas del Tribunal Supremo de Justicia (TSJ) de Bolivia disponibles en el sistema Génesis.

```
Total Archivos JSON Crudos:          90.277 (100.0%)
Total Archivos Markdown Generados:    90.277 (100.0%)
Resoluciones con Fichas Doctrinales:  36.504 (40.4%)
Total Fichas Doctrinales Extraídas:   85.965
Resoluciones con Contenido de Texto:  87.369 (96.78%)
Resoluciones de Mero Trámite / Vacías: 2.908 (3.22%)
```

---

## 2. Análisis del Campo `tiene_html` y Estrategia de Parseo

El 100% de los documentos contiene el metadato booleano `tiene_html`:

| Valor de `tiene_html` | Cantidad de Archivos | Porcentaje | Comportamiento del Contenido |
| :--- | :--- | :--- | :--- |
| **`true`** | **46.689** | **51.72%** | Contenido formateado con etiquetas HTML (`<b>`, `<strong>`, `<h3>`, `<p style="...">`). |
| **`false`** | **43.588** | **48.28%** | Contenido en texto plano sin marcado HTML (escaneos OCR, resoluciones antiguas o tipeo directo). |

### Doble Ruta de Detección Implementada en el Conversor:
1. **Ruta HTML (`tiene_html = true`):**
   * Se identifican los encabezados de sección directamente en los nodos de texto de los elementos en negrita/título (`<b>`, `<strong>`, `<p style="...text-align:center...">`) **antes** de despojar las etiquetas HTML.
   * Evita falsos positivos de palabras en mayúsculas dentro del cuerpo del texto.
2. **Ruta Texto Plano (`tiene_html = false`):**
   * Se aplican expresiones regulares multilínea con límites de línea (`^\s*...`) para capturar cabeceras de sección estándar y variantes históricas (`VISTOS`, `CONSIDERANDO`, `I. ANTECEDENTES`, `POR TANTO`, `FALLO`, etc.).

---

## 3. Censo de Estructuración y Análisis de Fallbacks (0.16%)

Tras procesar los 90.277 documentos con el conversor masivo con doble ruta, se realizó un censo exhaustivo sobre los frontmatters de los archivos `.md`:

```
======================================================================
CENSO COMPLETO DE ESTRUCTURACIÓN (90.277 ARCHIVOS)
======================================================================
1. Documentos con contenido de texto:       87.369 (96.78%)
   - Con secciones detectadas exitosamente: 87.231 (99.84%)
   - Sin secciones detectadas (Fallback):      138  (0.16%)

2. Documentos sin contenido (Mero trámite):  2.908  (3.22%)
   (Autos interlocutorios simples, decretos de providencia "Pase a despacho")
```

### Auditoría Forense de los 138 Archivos en Fallback (0.16%)
Se inspeccionó el 100% de los 138 casos donde `estructura_detectada = false`. Se clasificaron en 3 categorías de origen:
1. **Textos Corruptos / Binarios en Origen TSJ (~45 archivos):** Textos con basura de caracteres binarios o cadenas de caracteres rotos provenientes de la digitalización original en los años 90.
2. **Decretos de 1 a 2 Líneas (~60 archivos):** Providencias del tipo *"Regístrese, hágase saber y devuélvase"* que carecen formalmente de partes procesales (*VISTOS*, *CONSIDERANDO* o *POR TANTO*).
3. **Sentencias en formato telegrama / acta procesal (~33 archivos):** Actas breves de juramento o posesión registradas con número de resolución.

> **Conclusión de Calidad:** La tasa de éxito en detección de estructura de fallos reales es de **`99.84%`**, garantizando que prácticamente ningún documento de valor jurisprudencial quedó sin estructurar.

---

## 4. Censo de Truncamiento de Partes (`demandante` / `demandado`)

Se auditó la integridad de los nombres de partes procesales en las 90.277 resoluciones:

| Estado de los Nombres | Demandante | Demandado | Total Global |
| :--- | :--- | :--- | :--- |
| **Completos / Limpios** | **89.636 (99.29%)** | **88.004 (97.48%)** | **87.387 (96.80% limpios en ambos)** |
| **Truncados en origen (terminan en `...`)** | **641 (0.71%)** | **2.273 (2.52%)** | **2.890 (3.20%)** |

* Los truncamientos se originan en el formulario web del TSJ (límite de caracteres en la base de datos de origen).
* En el pipeline de Markdown, se preserva el texto original y se extraen los nombres completos desde la sección `## VISTOS` durante la indexación relacional.

---

## 5. Estadísticas de Extensión y Longitud de Tokens por Sección

A partir de una muestra representativa de 10.000 resoluciones analizadas, se obtuvieron las siguientes métricas de longitud:

| Sección | Caracteres Promedio | Tokens Estimados (~chars/4) | Propósito en el RAG |
| :--- | :--- | :--- | :--- |
| **Metadatos y Frontmatter** | ~550 caracteres | ~137 tokens | Filtrado relacional estricto |
| **Vistos (Antecedentes)** | ~700 caracteres | ~175 tokens | Contexto procesal / antecedentes |
| **Fichas Doctrinales (Ratio / Máxima)** | **~1.290 caracteres** | **~320 tokens** | **Núcleo de recuperación semántica** |
| **Fallo / Por Tanto** | ~1.700 caracteres | ~425 tokens | Resultado resolutivo del recurso |
| **Fundamentos de la Resolución** | ~6.700 caracteres | ~1.690 tokens | Argumentación y doctrina extendida |

### Distribución de Chunks Resultantes:
* **Fichas Doctrinales (`origen_chunk = 'ficha'`):** **85.965 chunks** con promedio de **229 tokens**.
* **Cuerpo Procesal (`origen_chunk = 'cuerpo_fallo'`):** **1.431.467 chunks** con promedio de **252 tokens**.
* **Total Chunks en Base de Datos:** **1.517.432 chunks**.

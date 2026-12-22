# Política de Seguridad (`SECURITY.md`)

La seguridad técnica y la protección de datos son pilares fundamentales en **AFIRUIS — Open Law Bolivia**.

## 1. Versiones Soportadas

| Versión / Rama | Soporte de Seguridad |
| :--- | :--- |
| `main` (última versión estable) | Soportada |
| Ramas anteriores / archivadas | Sin soporte |

---

## 2. Divulgación Responsable de Vulnerabilidades

Si descubres una vulnerabilidad de seguridad en el backend (`jurisprudencia-mcp/`), en el frontend (`frontend/`), en los pipelines de ingesta o en las configuraciones de despliegue:

- **NO** abras un *Issue* público ni publiques detalles del fallo en redes o pull requests antes de su mitigación.
- **Reporta de forma privada** utilizando la pestaña **Security -> Advisories -> Report a vulnerability** en el repositorio de GitHub (GitHub Private Vulnerability Reporting), o contactando directamente a los mantenedores del repositorio.
- Incluye en tu reporte:
  - Descripción clara de la vulnerabilidad y su impacto potencial (ej. inyección SQL, exposición de credenciales, SSRF, XSS, bypass de validación).
  - Pasos reproducibles o prueba de concepto mínima.
  - Versión, commit o archivo afectado.

Nos comprometemos a acusar recibo del reporte dentro de los primeros **5 días hábiles** y coordinar contigo el parche y la divulgación responsable.

---

## 3. Privacidad y Protección de Datos en Expedientes Judiciales

> [!CAUTION]
> **Nunca subas expedientes privados, memoriales reales o documentos con datos personales identificables (PII) a APIs públicas de LLM, issues o commits.**

Al utilizar o desarrollar sobre AFIRUIS, ten en cuenta:

1. **Datos sensibles y reserva legal:** Los procesos judiciales (especialmente en materia familiar, niñez y adolescencia, penal o laboral) contienen nombres completos, números de cédula, domicilios, antecedentes médicos y datos de menores o víctimas protegidas.
2. **Proveedores LLM externos:** Si configuras un proveedor externo en la nube (OpenAI, DeepSeek, Groq, etc.), cualquier consulta enviada por la aplicación se transmite a terceros. Para causas reales o confidenciales:
   - **Anonimiza y seudonimiza** nombres, identificadores y hechos identificables antes de realizar consultas.
   - O despliega modelos locales/privados (vLLM, Ollama o infraestructura autoalojada) mediante la capa Model Factory de `src/config.py`.
3. **Prohibido en el repositorio:** No adjuntes capturas, archivos `.pdf`, `.docx`, volcados de logs ni fixtures de prueba que contengan expedientes reales privados. Todo dataset de prueba debe usar datos públicos oficiales anonimizados o casos sintéticos.

---

## 4. Gestión Segura de API Keys y Secretos

- **Nunca hagas commit de archivos `.env`** ni credenciales en código fuente, scripts o documentación.
- Utiliza únicamente archivos de plantilla `.env.example` con valores de ejemplo ficticios.
- Separa credenciales entre entornos locales, pruebas y producción, y aplica el principio de mínimo privilegio en usuarios de PostgreSQL (`pgvector`).
- Si una API key (OpenAI, proveedores compatibles, tokens de base de datos) se expone accidentalmente en un commit o log:
  1. **Revoca y rota la clave inmediatamente** en el proveedor correspondiente.
  2. Reporta la exposición al equipo mantenedor para sanear el historial si corresponde.

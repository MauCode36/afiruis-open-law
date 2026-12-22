## Descripción

<!-- Describe brevemente los cambios realizados y el problema que resuelven. -->

**Issue relacionado:** #<!-- número de issue -->

## Tipo de cambio

- [ ] `feat`: Nueva funcionalidad o *Jurisdiction Pack*
- [ ] `fix`: Corrección de error
- [ ] `refactor`: Refactorización sin cambio de comportamiento externo
- [ ] `docs`: Documentación o reportes en `docs/`
- [ ] `test`: Pruebas unitarias / evaluación
- [ ] `ci` / `chore`: Mantenimiento, dependencias o workflows

## Checklist de Calidad y Gobernanza

### Seguridad y Cumplimiento Legal
- [ ] No se incluyen secretos, claves API ni archivos `.env`.
- [ ] No se incluyen expedientes privados ni datos personales identificables (PII) en código, pruebas o fixtures.
- [ ] Los textos normativos/jurisprudenciales citados provienen de fuentes oficiales públicas.

### Reglas de Arquitectura AFIRUIS (si aplica al backend)
- [ ] Se utiliza exclusivamente `get_llm()` / `get_embeddings()` de `src/config.py` (Model Factory).
- [ ] Los prompts están centralizados en `src/prompts.py` y no contienen normas ni artículos hardcodeados para forzar pruebas.
- [ ] `grounding_check_node` se mantiene 100 % determinístico en Python puro (sin LLM).
- [ ] Nuevos scripts ubicados en `scripts/`, documentación en `docs/` y docstrings en español actualizados.

### Verificación Local
- [ ] Backend: `ruff check src tests` ejecutado sin errores.
- [ ] Backend: `pytest -v -m "not integration"` ejecutado y aprobado.
- [ ] Frontend: `npm run lint` y `npm run build` ejecutados sin errores.

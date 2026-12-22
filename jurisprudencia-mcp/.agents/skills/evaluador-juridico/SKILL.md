---
name: evaluador-juridico
description: Audita y evalúa dictámenes jurídicos, respuestas legales o resoluciones sobre derecho boliviano (TSJ / TCP) con severidad forense objetiva, detectando alucinaciones, falsas citas normativas, contradicciones internas máxima vs ratio y deficiencias procesales.
---

# Skill: Auditoría y Evaluación Jurídica Forense (AFIRUIS)

Esta skill permite activar la auditoría forense implacable del agente **`evaluador_juridico`** sobre cualquier dictamen, memorando, demanda o respuesta legal en el Estado Plurinacional de Bolivia.

## Cuándo activar esta Skill
- Cuando el usuario solicite evaluar, auditar, calificar o revisar la calidad técnica o dogmática de una respuesta jurídica.
- Cuando se termine de implementar o refactorizar un nodo del pipeline de AFIRUIS y se requiera validar objetivamente si mejoró la precisión forense.

## Procedimiento de Auditoría
1. **Identificar la Consulta y la Respuesta:** Extraer la pregunta jurídica y el texto completo del dictamen o respuesta a auditar.
2. **Invocar al Subagente Evaluador:**
   Llamar a `invoke_subagent` con:
   - `TypeName`: `"evaluador_juridico"`
   - `Role`: `"Auditor Forense de Derecho Boliviano"`
   - `Prompt`: Incluir la consulta original y la respuesta íntegra a auditar.
3. **Criterios de Evaluación:**
   - **Contradicciones Internas:** ¿La máxima contradice los hechos reales o la ratio decidendi?
   - **Exactitud Normativa:** ¿Los artículos existen, están vigentes y dicen exactamente lo que se afirma? ¿Se citan normas derogadas sin aclaración?
   - **Grounding Jurisprudencial:** ¿Los Autos Supremos o SCP resuelven el supuesto concreto? ¿Los enlaces son fidedignos y desambiguados?
   - **Estrategia y Carga Probatoria:** ¿Se consideran las excepciones patronales o de la contraparte? ¿Se aplica la carga probatoria correspondiente (ej. Art. 66 CPT)?
4. **Devolver el Reporte Estructurado:**
   Entregar el dictamen con desglose de penalizaciones y calificación sobre 10.

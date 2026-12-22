# Walkthrough: Sistema Multiagente LangGraph con Memoria Multi-turno (AFIRUIS)

Se ha completado e integrado con éxito la arquitectura de **Memoria y Contexto Conversacional Multi-turno** para el asistente legal **AFIRUIS**.

---

## 1. Arquitectura de Memoria Implementada

```
                                  Turno de Conversación
                                            │
                                            ▼
                             ┌─────────────────────────────┐
                             │  Historial de Mensajes      │ (Persistido por thread_id
                             │  (messages: AnyMessage)     │  usando MemorySaver)
                             └──────────────┬──────────────┘
                                            │
                                            ▼
                             ┌─────────────────────────────┐
                             │   context_node              │ (Detecta pronombres o elipsis
                             │   (Query Rewriter)          │  y produce consulta auto-contenida)
                             └──────────────┬──────────────┘
                                            │
                                            ▼
                             ┌─────────────────────────────┐
                             │   router_node               │ (Clasificador Semántico Dinámico)
                             └──────────────┬──────────────┘
                                            │
                     ┌──────────────────────┴──────────────────────┐
                     ▼                                             ▼
          ['conversacion_node']                  ['jurisprudencia_node', 'leyes_node']
          (Respuestas de cortesía)                 (Búsqueda HNSW + Lexivox)
                     │                                             │
                     │                                             ▼
                     │                                      sintesis_node
                     │                                      (Redacción con contexto previo)
                     │                                             │
                     │                                             ▼
                     │                                    grounding_check_node
                     │                                    (Verificación y guardado en memoria)
                     ▼                                             ▼
          ═════════════════════════════════════════════════════════════
                              Respuesta Final al Abogado
```

---

## 2. Prueba de Diálogo Real Validada (3 Turnos Consecutivos)

* **Sesión:** `test_session_51d3a0`

### Turno 1: Apertura de Caso
* **Abogado:** *"¿Cuáles son los requisitos esenciales de un contrato de anticresis en Bolivia?"*
* **Nodos Ejecutados:** `['leyes_node']`
* **Resultado:** Explica la figura, formalidades de documento público y registro en Derechos Reales.

### Turno 2: Pregunta de Seguimiento Contextual (Dependencia de Memoria)
* **Abogado:** *"¿Y cuál es el plazo máximo de ese contrato según el Código Civil que mencionaste?"*
* **Reformulación Contextual Automática:** `"¿Cuál es el plazo máximo del contrato de anticresis según el Código Civil de Bolivia?"`
* **Nodos Ejecutados:** `['leyes_node']`
* **Resultado:** Localiza y cita la duración y limitaciones del plazo legal de la anticresis sin perder el hilo.

### Turno 3: Cortesía / Cierre
* **Abogado:** *"Muchas gracias AFIRUIS, muy clara la explicación."*
* **Nodos Ejecutados:** `['conversacion_node']`
* **Resultado:** Responde de forma cordial y personalizada manteniendo la identidad de AFIRUIS.

---

## 3. Comandos de Operación

### Modo Interactivo con Memoria de Sesión:
```bash
python src/main.py
```
*(Permite dialogar continuamente; al escribir `nueva` o `reset` se reinicia la memoria de la sesión).*

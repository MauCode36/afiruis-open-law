# Cliente Web AFIRUIS — Open Law Bolivia

Interfaz web interactiva para **AFIRUIS**, el asistente multiagente de investigación jurídica para el Derecho del Estado Plurinacional de Bolivia. Diseñada para ofrecer trazabilidad en tiempo real del razonamiento multiagente, inspección de resoluciones judiciales y auditoría visual de citas verificadas (*grounding*).

---

## 🛠️ Stack Tecnológico

- **Framework UI:** [React 19](https://react.dev/) + [TypeScript](https://www.typescriptlang.org/)
- **Bundler / Dev Server:** [Vite 8](https://vite.dev/) (`@vitejs/plugin-react`)
- **Estilos y Diseño:** [Tailwind CSS v4](https://tailwindcss.com/) (`@tailwindcss/vite`) + 5 temas jurídicos configurables (`Obsidian`, `Amber`, `Emerald`, `Burgundy`, `Midnight`) con soporte claro/oscuro
- **Componentes UI:** [shadcn/ui](https://ui.shadcn.com/) sobre primitivos de [Radix UI](https://www.radix-ui.com/) e iconografía de [Lucide React](https://lucide.dev/)
- **Streaming & AI Tooling:** [Vercel AI SDK](https://sdk.vercel.ai/) (`ai`, `@ai-sdk/react`) + consumo SSE nativo con `ReadableStream`
- **Renderizado de Dictámenes:** `react-markdown` + `remark-gfm`

---

## 🧩 Arquitectura de Componentes y Hooks

```text
src/
├── App.tsx                                # Workspace principal (layout, sesiones, panel lateral y temas)
├── index.css                              # Tokens CSS Tailwind v4 y 5 paletas jurídicas (light/dark)
├── hooks/
│   ├── useAfiruisStream.ts                # Hook SSE en tiempo real contra POST /api/v1/chat/stream
│   └── useSessions.ts                     # Gestión de historial multi-turno y persistencia local
├── services/
│   ├── api.ts                             # Cliente REST para /api/v1/jurisprudencia/* y /api/v1/health
│   └── storage.ts                         # Persistencia de sesiones en navegador
├── types/
│   ├── chat.ts                            # Tipos de mensajes, pasos de agentes y resultado de grounding
│   └── jurisprudencia.ts                  # Modelos de resoluciones, fichas doctrinales, leyes y materias
└── components/
    ├── chat/
    │   ├── AgentStepTimeline.tsx          # Indicador en vivo del nodo LangGraph activo y número de paso
    │   ├── DogmaticCard.tsx               # Tarjetas de descomposición dogmática (Ratio Decidendi, Tesis)
    │   ├── GroundingBadges.tsx            # Insignias de fuentes auditadas y enlaces oficiales TSJ/Lexivox
    │   ├── ChatContainer.tsx              # Contenedor conversacional con auto-scroll e input flotante
    │   ├── ChatMessageItem.tsx            # Renderizado de turnos de usuario y dictámenes de AFIRUIS
    │   └── MarkdownRenderer.tsx           # Renderizado GFM de dictámenes jurídicos
    ├── artifact/
    │   ├── ArtifactPanel.tsx              # Panel lateral (drawer móvil / split desktop) de expedientes
    │   └── JurisprudenciaViewer.tsx       # Visor dual: Vista Web TSJ (iframe) y Fichas & Contenido
    ├── home/
    │   ├── HeroZeroState.tsx              # Pantalla inicial con selector de materia y sugerencias
    │   ├── PromptInputBox.tsx             # Caja de consulta con selector SearchableSelect de materia
    │   └── SuggestionGrid.tsx             # Consultas jurídicas sugeridas por materia
    ├── layout/
    │   ├── AppHeader.tsx                  # Cabecera con estado de sesión y controles de navegación
    │   ├── AppSidebar.tsx                 # Historial de conversaciones y selector de tema
    │   ├── MobileNavSheet.tsx             # Navegación responsive para dispositivos móviles
    │   └── ThemeSelector.tsx              # Selector de modo (Claro/Oscuro/Auto) y estilo jurídico
    └── ui/
        └── searchable-select.tsx          # Selector unificado con búsqueda en tiempo real y scroll
```

### Piezas Clave

- **`useAfiruisStream`** ([`src/hooks/useAfiruisStream.ts`](src/hooks/useAfiruisStream.ts)): Conecta mediante `fetch` + `ReadableStream` y `AbortController` al endpoint `POST /api/v1/chat/stream`. Procesa los eventos SSE `session`, `status`, `routing`, `data` (`jurisprudencia`, `leyes`, `analisis_estructurado`), `token`, `grounding`, `done` y `error`.
- **`AgentStepTimeline`** ([`src/components/chat/AgentStepTimeline.tsx`](src/components/chat/AgentStepTimeline.tsx)): Muestra el progreso en vivo de cada nodo del grafo LangGraph (`context_node`, `router_node`, `jurisprudencia_node`, `estructuracion_jurisprudencia`, `leyes_node`, `sintesis_node`, `grounding_check_node`).
- **`DogmaticCard`** ([`src/components/chat/DogmaticCard.tsx`](src/components/chat/DogmaticCard.tsx)): Presenta la descomposición estructurada de cada fallo (*Problema Jurídico*, *Ratio Decidendi*, *Tesis Doctrinal*) y permite abrir el expediente completo.
- **`GroundingBadges`** ([`src/components/chat/GroundingBadges.tsx`](src/components/chat/GroundingBadges.tsx)): Muestra las citas verificadas determinísticamente por el backend, diferenciando acceso directo al visor interno y enlace oficial externo.
- **`ArtifactPanel` & `JurisprudenciaViewer`** ([`src/components/artifact/ArtifactPanel.tsx`](src/components/artifact/ArtifactPanel.tsx), [`src/components/artifact/JurisprudenciaViewer.tsx`](src/components/artifact/JurisprudenciaViewer.tsx)): Panel lateral responsive con doble modo de lectura (*Vista Web TSJ* vía `/api/v1/jurisprudencia/render/{id}` y *Fichas & Contenido* vía `/api/v1/jurisprudencia/contenido/{id}`).

---

## ⚙️ Variables de Entorno

Copia el archivo de ejemplo y ajusta la URL del backend FastAPI si no corre en el puerto local por defecto:

```bash
cp .env.example .env
```

| Variable | Valor por defecto | Descripción |
| :--- | :--- | :--- |
| `VITE_API_URL` | `http://localhost:8000` | URL base del servidor FastAPI de AFIRUIS (`jurisprudencia-mcp`). |

> Nunca subas archivos `.env` al repositorio. El archivo `.gitignore` excluye `.env` y `.env.*`, manteniendo únicamente `.env.example`.

---

## 🚀 Instalación y Scripts Disponibles

Requiere **Node.js 22+** y `npm`.

```bash
# 1. Instalar dependencias
npm ci

# 2. Iniciar servidor de desarrollo Vite (http://localhost:5173)
npm run dev

# 3. Ejecutar linter (oxlint)
npm run lint

# 4. Verificar tipos TypeScript y generar build de producción (dist/)
npm run build

# 5. Previsualizar build de producción localmente
npm run preview
```

Para detalles del protocolo SSE consumido por el cliente web, consulta [`API_SSE_GUIDE.md`](API_SSE_GUIDE.md) o [`../jurisprudencia-mcp/docs/API_SSE_GUIDE.md`](../jurisprudencia-mcp/docs/API_SSE_GUIDE.md).

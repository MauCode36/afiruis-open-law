## UI DE Afiruis IA legal boliviana
Chat interactivo con IA legal boliviana de consulta de normativas

## Stack
- Nextjs 16 app router
- react 19
- typescript
- Tailwind CSS
- shadcn UI
- AI SDK
- tailwindcss animate presence

## Componentes 
usa los componentes de Shadcn UI con el helper AI SDK 
No mas de 250 lineas por componente, si sobrepasa usa hooks, utils, services.
Todo typado correctamente
usa colores de theme siempre no colores fijos estaticos

### Selectores y Desplegables
- **Único selector permitido:** Usar exclusivamente el componente `SearchableSelect` (`@/components/ui/searchable-select`) para cualquier menú desplegable, selección de materias, filtros o combobox.
- Debe tener siempre habilitado el **scroll** (`ScrollArea`/`overflow-y-auto`), búsqueda integrada en tiempo real y soporte responsive con tokens del tema.

## Responsive

Cada componente y pantalla debe ser respondive con mobiles y tablets
para la versiones mobiles ajusta bien los padding 16px del borde es el standar no mas ni menos


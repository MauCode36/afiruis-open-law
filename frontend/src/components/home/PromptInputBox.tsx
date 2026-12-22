import React, { useState, useRef, useEffect } from 'react'
import { ArrowUp, Square, Plus, Sparkles, Mic, BookOpen } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { SearchableSelect } from '@/components/ui/searchable-select'
import { MATERIAS_LEGALES, type MateriaLegal } from '@/types/jurisprudencia'

interface PromptInputBoxProps {
  onSubmit: (prompt: string, materia?: MateriaLegal) => void
  isStreaming?: boolean
  onStopStreaming?: () => void
  placeholder?: string
  currentMateria?: MateriaLegal
  onSelectMateria?: (materia: MateriaLegal) => void
  variant?: 'hero' | 'floating' | 'bottom'
}

export const PromptInputBox: React.FC<PromptInputBoxProps> = ({
  onSubmit,
  isStreaming = false,
  onStopStreaming,
  placeholder = 'Pregunta lo que quieras sobre la legislación boliviana...',
  currentMateria = 'Automático',
  onSelectMateria,
  variant = 'hero',
}) => {
  const [input, setInput] = useState('')
  const [internalMateria, setInternalMateria] = useState<MateriaLegal>(currentMateria)
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  const activeMateria = onSelectMateria ? currentMateria : internalMateria

  // Autoajuste dinámico de altura del textarea
  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto'
      textareaRef.current.style.height = `${Math.min(textareaRef.current.scrollHeight, 180)}px`
    }
  }, [input])

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  const handleSend = () => {
    if (!input.trim() || isStreaming) return
    onSubmit(input.trim(), activeMateria)
    setInput('')
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto'
    }
  }

  const handleMateriaChange = (materia: MateriaLegal) => {
    if (onSelectMateria) {
      onSelectMateria(materia)
    } else {
      setInternalMateria(materia)
    }
  }

  const isHero = variant === 'hero'

  return (
    <div
      className={`w-full transition-all duration-300 ${
        isHero ? 'max-w-2xl mx-auto' : 'w-full'
      }`}
    >
      <div
        className={`relative flex flex-col rounded-3xl border border-border/90 bg-secondary/85 dark:bg-secondary/75 shadow-xl backdrop-blur-2xl transition-all focus-within:border-primary/50 focus-within:ring-2 focus-within:ring-primary/20 focus-within:bg-secondary/95 ${
          isHero ? 'p-3.5 sm:p-4' : 'p-3 sm:p-3.5'
        }`}
      >
        {/* Barra superior de contexto y selector de materia dentro de la burbuja */}
        <div className="flex items-center justify-between pb-2 mb-1 border-b border-border/60 text-[11px] text-muted-foreground">
          <div className="flex items-center gap-1.5 font-medium">
            <Sparkles className="h-3.5 w-3.5 text-primary" />
            <span>AFIRUIS Lex AI</span>
          </div>

          <SearchableSelect<MateriaLegal>
            options={MATERIAS_LEGALES}
            value={activeMateria}
            onChange={handleMateriaChange}
            triggerPrefix="Materia:"
            triggerIcon={<BookOpen className="h-3 w-3" />}
            searchPlaceholder="Buscar materia..."
            title="Especialidad Jurídica"
            contentWidth="w-56"
            align="end"
          />
        </div>

        {/* Textarea multilínea */}
        <textarea
          ref={textareaRef}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          rows={isHero ? 2 : 1}
          placeholder={placeholder}
          disabled={isStreaming}
          className="w-full resize-none bg-transparent px-1 pt-0.5 text-sm sm:text-base text-foreground placeholder:text-muted-foreground/80 focus:outline-none disabled:opacity-50 min-h-[38px] max-h-[180px] leading-relaxed"
        />

        {/* Barra de Acciones Inferior */}
        <div className="flex items-center justify-between pt-2">
          {/* Herramientas / Adjuntos a la izquierda */}
          <div className="flex items-center gap-1.5">
            <Button
              type="button"
              variant="secondary"
              size="icon"
              className="h-8 w-8 sm:h-9 sm:w-9 rounded-full bg-background/70 hover:bg-background text-muted-foreground hover:text-foreground transition-colors border border-border/50"
              title="Adjuntar o añadir opciones"
            >
              <Plus className="h-4 w-4" />
            </Button>
          </div>

          {/* Acciones a la derecha (Mic / Enviar / Detener) */}
          <div className="flex items-center gap-1.5 sm:gap-2">
            {!isStreaming && (
              <Button
                type="button"
                variant="ghost"
                size="icon"
                className="h-8 w-8 sm:h-9 sm:w-9 rounded-full text-muted-foreground hover:text-foreground hover:bg-background/60 transition-colors"
                title="Búsqueda por voz (Próximamente)"
              >
                <Mic className="h-4 w-4" />
              </Button>
            )}

            {isStreaming ? (
              <Button
                type="button"
                size="icon"
                onClick={onStopStreaming}
                variant="destructive"
                className="h-8 w-8 sm:h-9 sm:w-9 rounded-full shadow-md animate-pulse"
                title="Detener respuesta"
              >
                <Square className="h-3.5 w-3.5 fill-current" />
              </Button>
            ) : (
              <Button
                type="button"
                size="icon"
                onClick={handleSend}
                disabled={!input.trim()}
                className="h-8 w-8 sm:h-9 sm:w-9 rounded-full shadow-md bg-primary text-primary-foreground hover:opacity-95 disabled:opacity-40 transition-all hover:scale-105 active:scale-95"
                title="Enviar consulta"
              >
                <ArrowUp className="h-4 w-4 sm:h-4.5 sm:w-4.5" />
              </Button>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}


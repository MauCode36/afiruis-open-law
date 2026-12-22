import React from 'react'
import { Sparkles, CheckCircle2 } from 'lucide-react'
import { PromptInputBox } from './PromptInputBox'
import { SuggestionGrid } from './SuggestionGrid'
import type { MateriaLegal } from '@/types/jurisprudencia'

interface HeroZeroStateProps {
  onSubmit: (prompt: string, materia?: MateriaLegal) => void
  isStreaming?: boolean
  onStopStreaming?: () => void
  currentMateria?: MateriaLegal
  onSelectMateria?: (materia: MateriaLegal) => void
}

export const HeroZeroState: React.FC<HeroZeroStateProps> = ({
  onSubmit,
  isStreaming = false,
  onStopStreaming,
  currentMateria = 'Automático',
  onSelectMateria,
}) => {
  return (
    <div className="flex-1 w-full h-full overflow-y-auto flex flex-col items-center justify-start sm:justify-center px-4 py-6 sm:p-6 lg:p-8 max-w-4xl mx-auto animate-in fade-in-50 duration-300">
      {/* Insignia / Ícono Central */}
      <div className="mb-6 flex flex-col items-center text-center space-y-3">
        <div className="relative flex h-16 w-16 items-center justify-center rounded-2xl border border-primary/20 bg-card shadow-lg ring-8 ring-primary/10 overflow-hidden">
          <img
            src="/logo.jpg"
            alt="AFIRUIS Bolivia"
            className="h-full w-full object-cover"
            onError={(e) => {
              e.currentTarget.style.display = 'none'
            }}
          />
          <div className="absolute -top-1 -right-1 flex h-4 w-4 items-center justify-center rounded-full bg-accent text-accent-foreground border border-background">
            <Sparkles className="h-2.5 w-2.5 text-primary" />
          </div>
        </div>

        {/* Título Principal */}
        <h1 className="text-2xl sm:text-3xl lg:text-4xl font-bold tracking-tight text-foreground max-w-xl text-center leading-tight">
          ¿En qué puedo asesorarte hoy sobre la legislación boliviana?
        </h1>

        {/* Subtítulo Descriptivo */}
        <p className="text-xs sm:text-sm text-muted-foreground max-w-lg text-center leading-relaxed">
          Consulta precedentes del Tribunal Supremo de Justicia, leyes vigentes en Lexivox y análisis dogmático con citas verificadas.
        </p>
      </div>

      {/* Caja de Entrada de Prompt Hero */}
      <PromptInputBox
        onSubmit={onSubmit}
        isStreaming={isStreaming}
        onStopStreaming={onStopStreaming}
        currentMateria={currentMateria}
        onSelectMateria={onSelectMateria}
        variant="hero"
      />

      {/* Píldoras de Preguntas Frecuentes */}
      <SuggestionGrid onSelectSuggestion={(query, materia) => onSubmit(query, materia)} />

      {/* Fuentes y Garantía */}
      <div className="mt-8 flex flex-wrap items-center justify-center gap-4 text-[11px] text-muted-foreground border-t border-border/40 pt-4 w-full max-w-2xl">
        <div className="flex items-center gap-1">
          <CheckCircle2 className="h-3.5 w-3.5 text-primary" />
          <span>Precedentes TSJ Bolivia</span>
        </div>
        <div className="flex items-center gap-1">
          <CheckCircle2 className="h-3.5 w-3.5 text-primary" />
          <span>Legislación Lexivox</span>
        </div>
        <div className="flex items-center gap-1">
          <CheckCircle2 className="h-3.5 w-3.5 text-primary" />
          <span>Auditoría de Grounding Oficial</span>
        </div>
      </div>
    </div>
  )
}

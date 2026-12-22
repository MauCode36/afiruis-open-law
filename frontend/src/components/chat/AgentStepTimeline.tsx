import React from 'react'
import { Loader2, Sparkles } from 'lucide-react'
import type { AgentStep } from '@/types/chat'
import { Badge } from '@/components/ui/badge'

interface AgentStepTimelineProps {
  steps: AgentStep[]
  isStreaming?: boolean
}

export const AgentStepTimeline: React.FC<AgentStepTimelineProps> = ({ steps, isStreaming }) => {
  if (!isStreaming || !steps || steps.length === 0) return null

  // Mostrar únicamente el paso activo actual
  const currentStep = steps[steps.length - 1]
  const currentStepNumber = steps.length

  return (
    <div className="my-2.5 rounded-xl border border-primary/30 bg-primary/5 p-3 text-xs shadow-2xs backdrop-blur-xs transition-all duration-300 animate-in fade-in-50">
      {/* Paso activo en vivo */}
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2.5 min-w-0 flex-1">
          <div className="flex h-6 w-6 items-center justify-center rounded-lg bg-primary/15 text-primary shrink-0">
            <Loader2 className="h-3.5 w-3.5 animate-spin text-primary" />
          </div>

          <div className="flex flex-col min-w-0 flex-1">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="font-semibold text-foreground text-xs leading-snug break-words">
                {currentStep.message || 'Procesando consulta...'}
              </span>
              {currentStep.node && currentStep.node !== 'status' && (
                <span className="text-[9px] font-mono uppercase px-1.5 py-0.5 rounded bg-primary/10 text-primary border border-primary/20 shrink-0 font-medium">
                  {currentStep.node}
                </span>
              )}
            </div>
          </div>
        </div>

        <Badge
          variant="secondary"
          className="text-[10px] px-2 py-0.5 font-medium bg-primary/10 text-primary border border-primary/20 shrink-0 animate-pulse"
        >
          <span className="flex items-center gap-1">
            <span className="h-1.5 w-1.5 rounded-full bg-primary animate-ping" />
            Paso {currentStepNumber}
          </span>
        </Badge>
      </div>

      {/* Indicador de síntesis jurídica en curso */}
      <div className="flex items-center gap-1.5 pt-2 mt-2 border-t border-primary/15 text-[11px] text-primary italic font-medium">
        <Sparkles className="h-3 w-3 shrink-0 animate-pulse" />
        <span>Sintetizando fundamentación y jurisprudencia...</span>
      </div>
    </div>
  )
}

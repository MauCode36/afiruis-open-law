import React, { useState } from 'react'
import { User, Copy, Check, AlertCircle } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import type { ChatMessage } from '@/types/chat'
import { AgentStepTimeline } from './AgentStepTimeline'
import { DogmaticCard } from './DogmaticCard'
import { GroundingBadges } from './GroundingBadges'
import { MarkdownRenderer } from './MarkdownRenderer'

interface ChatMessageItemProps {
  message: ChatMessage
  onOpenArtifact?: (identificador: string | number) => void
}

export const ChatMessageItem: React.FC<ChatMessageItemProps> = ({ message, onOpenArtifact }) => {
  const [copied, setCopied] = useState(false)
  const isUser = message.role === 'user'

  const handleCopy = () => {
    navigator.clipboard.writeText(message.content)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  if (isUser) {
    return (
      <div className="flex justify-end w-full my-2 animate-in fade-in-50 duration-300">
        <div className="flex items-start gap-2.5 max-w-[85%] sm:max-w-[75%]">
          <div className="flex-1 bg-slate-900 dark:bg-slate-950 text-white p-3 sm:p-3.5 rounded-2xl rounded-tr-xs shadow-md border border-slate-800/80 dark:border-slate-800/60 text-xs sm:text-sm leading-relaxed break-words">
            <div className="text-[11px] font-semibold text-sky-400 mb-1">Tú</div>
            <p className="whitespace-pre-wrap text-white font-normal">{message.content}</p>
          </div>
          <div className="shrink-0 mt-0.5">
            <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-slate-900 dark:bg-slate-950 text-sky-300 border border-slate-800/80 shadow-xs">
              <User className="h-3.5 w-3.5" />
            </div>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="w-full my-3 p-3.5 sm:p-4 rounded-2xl bg-card border border-border/80 shadow-2xs transition-all duration-300 animate-in fade-in-50">
      {/* Cabecera del Asistente */}
      <div className="flex items-center justify-between gap-2 pb-2.5 mb-2.5 border-b border-border/50">
        <div className="flex items-center gap-2 min-w-0">
          <div className="flex h-7 w-7 items-center justify-center rounded-lg overflow-hidden border border-border bg-card shrink-0 shadow-xs">
            <img
              src="/logo.jpg"
              alt="AFIRUIS"
              className="h-full w-full object-cover"
              onError={(e) => {
                e.currentTarget.style.display = 'none'
              }}
            />
          </div>
          <div className="flex items-center gap-1.5 min-w-0">
            <span className="text-xs sm:text-sm font-bold text-foreground truncate">
              AFIRUIS Asistente Legal
            </span>
            {message.materia && message.materia !== 'General' && (
              <Badge variant="outline" className="text-[9px] px-1.5 py-0 h-4 border-border shrink-0">
                {message.materia}
              </Badge>
            )}
          </div>
        </div>

        {message.content && (
          <Button
            variant="ghost"
            size="icon"
            onClick={handleCopy}
            className="h-7 w-7 text-muted-foreground hover:text-foreground"
            title="Copiar respuesta"
          >
            {copied ? <Check className="h-3.5 w-3.5 text-primary" /> : <Copy className="h-3.5 w-3.5" />}
          </Button>
        )}
      </div>

      {/* Pasos Multi-Agente en Vivo */}
      {message.steps && message.steps.length > 0 && (
        <AgentStepTimeline steps={message.steps} isStreaming={message.isStreaming} />
      )}

      {/* Contenido del Dictamen con Markdown Renderer */}
      {message.content ? (
        <div className="pt-1">
          <MarkdownRenderer content={message.content} />
        </div>
      ) : message.isStreaming ? (
        <div className="flex items-center gap-2 text-xs text-muted-foreground italic py-2">
          <span className="inline-block h-2 w-2 rounded-full bg-primary animate-ping" />
          <span>Generando dictamen jurídico boliviano...</span>
        </div>
      ) : null}

      {/* Tarjeta Dogmática de Ratio Decidendi */}
      {message.analisisEstructurado && message.analisisEstructurado.length > 0 && (
        <DogmaticCard
          analisis={message.analisisEstructurado}
          onOpenArtifact={onOpenArtifact}
        />
      )}

      {/* Citas y Fuentes Auditadas */}
      {message.grounding && (
        <GroundingBadges
          grounding={message.grounding}
          onOpenCitation={onOpenArtifact}
        />
      )}

      {/* Mensaje de Error */}
      {message.error && (
        <div className="flex items-center gap-2 p-2.5 rounded-lg bg-destructive/10 text-destructive text-xs border border-destructive/20 mt-2.5">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{message.error}</span>
        </div>
      )}
    </div>
  )
}

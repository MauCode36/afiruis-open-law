import React, { useRef, useEffect, useState, useCallback } from 'react'
import { ArrowDown } from 'lucide-react'
import type { ChatSession } from '@/types/chat'
import type { MateriaLegal } from '@/types/jurisprudencia'
import { ChatHeader } from './ChatHeader'
import { ChatMessageItem } from './ChatMessageItem'
import { PromptInputBox } from '@/components/home/PromptInputBox'
import { Button } from '@/components/ui/button'

interface ChatContainerProps {
  session: ChatSession
  onSendMessage: (query: string, materia?: MateriaLegal) => void
  isStreaming: boolean
  onStopStreaming: () => void
  onClearSession: () => void
  onOpenArtifact: (identificador: string | number) => void
  onSelectMateria?: (materia: MateriaLegal) => void
}

export const ChatContainer: React.FC<ChatContainerProps> = ({
  session,
  onSendMessage,
  isStreaming,
  onStopStreaming,
  onClearSession,
  onOpenArtifact,
  onSelectMateria,
}) => {
  const scrollContainerRef = useRef<HTMLDivElement>(null)
  const bottomRef = useRef<HTMLDivElement>(null)
  const [showScrollBottom, setShowScrollBottom] = useState(false)
  const [isAutoScrollLocked, setIsAutoScrollLocked] = useState(true)

  const scrollToBottom = useCallback((smooth = true) => {
    if (bottomRef.current) {
      bottomRef.current.scrollIntoView({
        behavior: smooth ? 'smooth' : 'auto',
        block: 'end',
      })
      setShowScrollBottom(false)
      setIsAutoScrollLocked(true)
    }
  }, [])

  // Detecta posición del scroll para mostrar botón flotante de scroll down
  const handleScroll = useCallback(() => {
    if (!scrollContainerRef.current) return
    const { scrollTop, scrollHeight, clientHeight } = scrollContainerRef.current
    const distanceFromBottom = scrollHeight - scrollTop - clientHeight

    if (distanceFromBottom > 160) {
      setShowScrollBottom(true)
      setIsAutoScrollLocked(false)
    } else {
      setShowScrollBottom(false)
      setIsAutoScrollLocked(true)
    }
  }, [])

  // Scroll suave al último mensaje cuando cambia la lista o contenido mientras esté al fondo
  useEffect(() => {
    if (isAutoScrollLocked) {
      scrollToBottom(true)
    }
  }, [
    session.messages,
    session.messages.map((m) => m.content).join(''),
    isAutoScrollLocked,
    scrollToBottom,
  ])

  return (
    <div className="flex-1 flex flex-col h-full overflow-hidden bg-background relative">
      {/* Cabecera de la Sesión */}
      <div className="shrink-0 z-10 bg-background/80 backdrop-blur-md border-b border-border/40">
        <ChatHeader session={session} onClearSession={onClearSession} />
      </div>

      {/* Contenedor relativo de mensajes e input flotante */}
      <div className="flex-1 relative overflow-hidden flex flex-col">
        {/* Lista de Mensajes con Scroll pasando por detrás del input */}
        <div
          ref={scrollContainerRef}
          onScroll={handleScroll}
          className="flex-1 overflow-y-auto px-4 py-4 sm:px-6 sm:py-6 space-y-4 max-w-4xl w-full mx-auto custom-scrollbar"
        >
          {session.messages.map((msg) => (
            <ChatMessageItem
              key={msg.id}
              message={msg}
              onOpenArtifact={onOpenArtifact}
            />
          ))}
          {/* Espaciador generoso para que el contenido nunca quede tapado por el input flotante */}
          <div ref={bottomRef} className="h-48 sm:h-56 shrink-0 pointer-events-none" aria-hidden="true" />
        </div>

        {/* Botón flotante para bajar al último mensaje */}
        {showScrollBottom && (
          <div className="absolute bottom-36 sm:bottom-40 left-1/2 -translate-x-1/2 z-30 transition-all animate-in fade-in zoom-in-95 duration-200">
            <Button
              type="button"
              size="icon"
              variant="secondary"
              onClick={() => scrollToBottom(true)}
              className="h-8 w-8 rounded-full shadow-lg bg-card/95 border border-border/80 text-muted-foreground hover:text-foreground hover:bg-card backdrop-blur-md transition-transform hover:scale-105"
              title="Ir al último mensaje"
            >
              <ArrowDown className="h-4 w-4" />
            </Button>
          </div>
        )}

        {/* Contenedor Flotante Inferior para el Input */}
        <div className="absolute bottom-0 inset-x-0 z-20 pointer-events-none px-4 pb-4 sm:px-6 sm:pb-6 pt-10 flex flex-col items-center justify-end bg-gradient-to-t from-background via-background/90 to-transparent">
          <div className="w-full max-w-3xl pointer-events-auto">
            <PromptInputBox
              onSubmit={onSendMessage}
              isStreaming={isStreaming}
              onStopStreaming={onStopStreaming}
              currentMateria={session.materia || 'Automático'}
              onSelectMateria={onSelectMateria}
              variant="floating"
              placeholder="Formula una repregunta o consulta complementaria..."
            />
          </div>
        </div>
      </div>
    </div>
  )
}


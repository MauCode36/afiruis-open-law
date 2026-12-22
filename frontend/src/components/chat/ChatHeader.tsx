import React, { useState } from 'react'
import { Copy, Check, Trash2 } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import type { ChatSession } from '@/types/chat'

interface ChatHeaderProps {
  session: ChatSession
  onClearSession: () => void
}

export const ChatHeader: React.FC<ChatHeaderProps> = ({ session, onClearSession }) => {
  const [copied, setCopied] = useState(false)

  const handleCopyAll = () => {
    const fullText = session.messages
      .map((m) => `${m.role === 'user' ? 'USUARIO' : 'AFIRUIS LEGAL'}:\n${m.content}`)
      .join('\n\n---\n\n')
    navigator.clipboard.writeText(fullText)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  return (
    <div className="flex items-center justify-between border-b border-border/80 bg-background/50 backdrop-blur-xs px-4 py-2.5">
      <div className="flex items-center gap-2 min-w-0 max-w-[60%] sm:max-w-[75%]">
        <div className="flex h-7 w-7 items-center justify-center rounded-lg overflow-hidden border border-border bg-card shrink-0">
          <img
            src="/logo.jpg"
            alt="Logo"
            className="h-full w-full object-cover"
            onError={(e) => {
              e.currentTarget.style.display = 'none'
            }}
          />
        </div>
        <div className="flex flex-col min-w-0">
          <h2 className="text-xs sm:text-sm font-bold text-foreground truncate">
            {session.title}
          </h2>
          <span className="text-[10px] text-muted-foreground">
            {session.messages.length} mensaje{session.messages.length === 1 ? '' : 's'}
          </span>
        </div>
      </div>

      <div className="flex items-center gap-1.5 shrink-0">
        {session.materia && session.materia !== 'General' && (
          <Badge variant="outline" className="text-[10px] px-2 py-0.5 border-border">
            {session.materia}
          </Badge>
        )}

        <Button
          variant="ghost"
          size="sm"
          onClick={handleCopyAll}
          className="h-7 px-2 text-xs text-muted-foreground hover:text-foreground gap-1"
          title="Copiar toda la conversación"
        >
          {copied ? <Check className="h-3 w-3 text-primary" /> : <Copy className="h-3 w-3" />}
          <span className="hidden sm:inline">Copiar Todo</span>
        </Button>

        <Button
          variant="ghost"
          size="icon"
          onClick={onClearSession}
          className="h-7 w-7 text-muted-foreground hover:text-destructive"
          title="Eliminar esta consulta"
        >
          <Trash2 className="h-3.5 w-3.5" />
        </Button>
      </div>
    </div>
  )
}

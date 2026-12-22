import React from 'react'
import { MoreVertical, Trash2, Copy, MessageSquare } from 'lucide-react'
import {
  DropdownMenu,
  DropdownMenuTrigger,
  DropdownMenuContent,
  DropdownMenuItem,
} from '@/components/ui/dropdown-menu'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import type { ChatSession } from '@/types/chat'

interface ChatItemRowProps {
  session: ChatSession
  isActive: boolean
  onSelect: () => void
  onDelete: () => void
}

export const ChatItemRow: React.FC<ChatItemRowProps> = ({
  session,
  isActive,
  onSelect,
  onDelete,
}) => {
  const handleCopyTitle = (e: React.MouseEvent) => {
    e.stopPropagation()
    navigator.clipboard.writeText(session.title)
  }

  return (
    <div
      onClick={onSelect}
      className={`group relative flex items-center justify-between gap-1.5 px-3 py-2 rounded-full text-xs cursor-pointer transition-all select-none w-full max-w-full overflow-hidden ${
        isActive
          ? 'bg-secondary text-foreground font-medium shadow-xs ring-1 ring-border/70'
          : 'text-muted-foreground hover:bg-secondary/50 hover:text-foreground'
      }`}
    >
      <div className="flex items-center gap-2 min-w-0 flex-1 overflow-hidden">
        <MessageSquare
          className={`h-3.5 w-3.5 shrink-0 transition-colors ${
            isActive ? 'text-primary' : 'text-muted-foreground/60 group-hover:text-muted-foreground'
          }`}
        />
        <span className="truncate block min-w-0 flex-1 text-xs leading-normal">
          {session.title}
        </span>
      </div>

      {session.materia && session.materia !== 'General' && session.materia !== 'Automático' && (
        <Badge
          variant="outline"
          className="text-[9px] px-1 py-0 h-3.5 border-border/80 shrink-0 font-normal opacity-75 hidden 2xl:inline-flex"
        >
          {session.materia}
        </Badge>
      )}

      {/* Botón de Tres Puntos (Menú de opciones estilo Gemini) */}
      <div className="shrink-0 flex items-center ml-0.5" onClick={(e) => e.stopPropagation()}>
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button
              variant="ghost"
              size="icon"
              className={`h-6 w-6 rounded-full transition-all cursor-pointer ${
                isActive
                  ? 'opacity-80 hover:opacity-100 hover:bg-background/70 text-foreground'
                  : 'opacity-0 group-hover:opacity-100 data-[state=open]:opacity-100 hover:bg-background/70 text-muted-foreground hover:text-foreground'
              }`}
              title="Opciones de consulta"
              aria-label="Opciones de consulta"
            >
              <MoreVertical className="h-3.5 w-3.5" />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-40 rounded-xl p-1 shadow-lg">
            <DropdownMenuItem
              onClick={handleCopyTitle}
              className="gap-2 text-xs cursor-pointer rounded-lg"
            >
              <Copy className="h-3.5 w-3.5 text-muted-foreground" />
              <span>Copiar título</span>
            </DropdownMenuItem>
            <DropdownMenuItem
              onClick={(e) => {
                e.stopPropagation()
                onDelete()
              }}
              className="gap-2 text-xs text-destructive focus:bg-destructive/10 focus:text-destructive cursor-pointer rounded-lg"
            >
              <Trash2 className="h-3.5 w-3.5" />
              <span>Eliminar</span>
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </div>
  )
}

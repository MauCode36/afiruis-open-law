import React, { useState, useMemo } from 'react'
import { Plus, Search, History, BookOpen, ChevronDown } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { ScrollArea } from '@/components/ui/scroll-area'
import { ChatItemRow } from './ChatItemRow'
import { ThemeSelector } from './ThemeSelector'
import type { ChatSession } from '@/types/chat'

interface AppSidebarProps {
  sessions: ChatSession[]
  activeSessionId: string | null
  onSelectSession: (id: string) => void
  onNewChat: () => void
  onDeleteSession: (id: string) => void
  onClearAll: () => void
  isOpen?: boolean
}

export const AppSidebar: React.FC<AppSidebarProps> = ({
  sessions,
  activeSessionId,
  onSelectSession,
  onNewChat,
  onDeleteSession,
  onClearAll,
  isOpen = true,
}) => {
  const [searchTerm, setSearchTerm] = useState('')

  const filteredSessions = useMemo(() => {
    if (!searchTerm.trim()) return sessions
    const term = searchTerm.toLowerCase()
    return sessions.filter((s) => s.title.toLowerCase().includes(term))
  }, [sessions, searchTerm])

  const groupedSessions = useMemo(() => {
    const today: ChatSession[] = []
    const yesterday: ChatSession[] = []
    const previous: ChatSession[] = []

    const now = new Date()
    const todayStart = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime()
    const yesterdayStart = todayStart - 86400000

    filteredSessions.forEach((s) => {
      if (s.updatedAt >= todayStart) {
        today.push(s)
      } else if (s.updatedAt >= yesterdayStart) {
        yesterday.push(s)
      } else {
        previous.push(s)
      }
    })

    return { today, yesterday, previous }
  }, [filteredSessions])

  if (!isOpen) return null

  const renderSessionGroup = (title: string, items: ChatSession[]) => {
    if (items.length === 0) return null
    return (
      <div className="mb-4 w-full">
        <div className="px-3 py-1 flex items-center justify-between text-[11px] font-medium text-muted-foreground/75 tracking-normal">
          <span>{title}</span>
          <ChevronDown className="h-3 w-3 opacity-60" />
        </div>
        <div className="space-y-1 mt-1 w-full">
          {items.map((session) => (
            <ChatItemRow
              key={session.id}
              session={session}
              isActive={session.id === activeSessionId}
              onSelect={() => onSelectSession(session.id)}
              onDelete={() => onDeleteSession(session.id)}
            />
          ))}
        </div>
      </div>
    )
  }

  return (
    <aside
      className={`w-72 shrink-0 border-r border-border/80 bg-card/40 backdrop-blur-xl flex-col h-[calc(100vh-3.5rem)] select-none transition-all shadow-xs overflow-hidden ${
        isOpen ? 'hidden md:flex' : 'hidden'
      }`}
    >
      {/* Botón Nueva Consulta & Buscador Superior */}
      <div className="p-3 border-b border-border/70 space-y-2.5">
        <Button
          onClick={onNewChat}
          className="w-full justify-start gap-2.5 h-9.5 px-3.5 rounded-full text-xs font-semibold shadow-xs bg-primary text-primary-foreground hover:opacity-95 transition-all cursor-pointer"
        >
          <Plus className="h-4 w-4" />
          <span>Nueva Consulta</span>
        </Button>

        {/* Buscador */}
        <div className="relative">
          <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-muted-foreground/70 pointer-events-none" />
          <Input
            placeholder="Buscar en historial..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="pl-8.5 pr-3 h-8 text-xs bg-background/60 border-border/80 rounded-full placeholder:text-muted-foreground/70 focus-visible:ring-1 focus-visible:ring-primary"
          />
        </div>
      </div>

      {/* Lista de Historial */}
      <ScrollArea className="flex-1 px-3 py-3 w-full">
        {sessions.length === 0 ? (
          <div className="flex flex-col items-center justify-center p-6 text-center text-muted-foreground space-y-2">
            <History className="h-6 w-6 opacity-40" />
            <p className="text-xs font-medium">Sin consultas previas</p>
            <p className="text-[11px] opacity-70">Tus sesiones se guardarán automáticamente en tu navegador.</p>
          </div>
        ) : (
          <>
            {renderSessionGroup('Hoy', groupedSessions.today)}
            {renderSessionGroup('Ayer', groupedSessions.yesterday)}
            {renderSessionGroup('Anteriores', groupedSessions.previous)}
          </>
        )}
      </ScrollArea>

      {/* Pie del Sidebar con Selector de Temas */}
      <div className="p-2.5 border-t border-border/80 bg-muted/15 space-y-2 shrink-0">
        <ThemeSelector />

        <div className="flex items-center justify-between text-[11px] text-muted-foreground px-1">
          <div className="flex items-center gap-1.5">
            <BookOpen className="h-3.5 w-3.5 text-primary" />
            <span>{sessions.length} consulta{sessions.length === 1 ? '' : 's'}</span>
          </div>
          {sessions.length > 0 && (
            <Button
              variant="ghost"
              size="sm"
              onClick={onClearAll}
              className="h-5 px-1.5 text-[10px] text-muted-foreground hover:text-destructive hover:bg-destructive/10 cursor-pointer"
            >
              Limpiar todo
            </Button>
          )}
        </div>
      </div>
    </aside>
  )
}

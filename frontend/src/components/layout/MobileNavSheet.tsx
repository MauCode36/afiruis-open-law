import React from 'react'
import { Plus, X, BookOpen } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { ScrollArea } from '@/components/ui/scroll-area'
import { Dialog, DialogPortal, DialogOverlay } from '@/components/ui/dialog'
import { Badge } from '@/components/ui/badge'
import { ThemeSelector } from './ThemeSelector'
import { ChatItemRow } from './ChatItemRow'
import type { ChatSession } from '@/types/chat'
import { MATERIAS_LEGALES, type MateriaLegal } from '@/types/jurisprudencia'

interface MobileNavSheetProps {
  isOpen: boolean
  onClose: () => void
  sessions: ChatSession[]
  activeSessionId: string | null
  selectedMateria?: MateriaLegal
  onSelectMateria?: (materia: MateriaLegal) => void
  onSelectSession: (id: string) => void
  onNewChat: () => void
  onDeleteSession: (id: string) => void
  onClearAll: () => void
}

export const MobileNavSheet: React.FC<MobileNavSheetProps> = ({
  isOpen,
  onClose,
  sessions,
  activeSessionId,
  selectedMateria = 'Automático',
  onSelectMateria,
  onSelectSession,
  onNewChat,
  onDeleteSession,
  onClearAll,
}) => {
  if (!isOpen) return null

  return (
    <Dialog open={isOpen} onOpenChange={(open) => !open && onClose()}>
      <DialogPortal>
        <DialogOverlay className="fixed inset-0 z-50 bg-black/60 backdrop-blur-xs" />
        <div className="fixed inset-y-0 left-0 z-50 w-[85%] max-w-[320px] bg-background border-r border-border shadow-2xl flex flex-col p-4">
          {/* Cabecera Móvil */}
          <div className="flex items-center justify-between pb-3 border-b border-border">
            <div className="flex items-center gap-2">
              <div className="flex h-7 w-7 items-center justify-center rounded-lg overflow-hidden border border-border bg-card">
                <img
                  src="/logo.jpg"
                  alt="AFIRUIS"
                  className="h-full w-full object-cover"
                  onError={(e) => {
                    e.currentTarget.style.display = 'none'
                  }}
                />
              </div>
              <span className="font-bold text-sm">AFIRUIS Bolivia</span>
            </div>
            <Button variant="ghost" size="icon" onClick={onClose} className="h-8 w-8">
              <X className="h-4 w-4" />
            </Button>
          </div>

          {/* Botón Nueva Consulta */}
          <div className="py-3">
            <Button
              onClick={() => {
                onNewChat()
                onClose()
              }}
              className="w-full justify-start gap-2 h-10 text-xs font-semibold shadow-xs cursor-pointer"
            >
              <Plus className="h-4 w-4" />
              <span>Nueva Consulta</span>
            </Button>
          </div>

          {/* Selector de Materia para Móvil */}
          {onSelectMateria && (
            <div className="pb-3 mb-2 border-b border-border">
              <div className="flex items-center justify-between text-[11px] font-semibold text-muted-foreground uppercase tracking-wider mb-2">
                <span className="flex items-center gap-1">
                  <BookOpen className="h-3.5 w-3.5 text-primary" />
                  Materia Jurídica
                </span>
                <Badge variant="outline" className="text-[10px] px-1.5 py-0 border-border">
                  {selectedMateria}
                </Badge>
              </div>
              <div className="grid grid-cols-2 gap-1.5">
                {MATERIAS_LEGALES.map((mat) => (
                  <button
                    key={mat}
                    onClick={() => {
                      onSelectMateria(mat)
                      onClose()
                    }}
                    className={`px-2 py-1.5 rounded-md text-xs text-left transition-colors truncate cursor-pointer ${
                      selectedMateria === mat
                        ? 'bg-primary text-primary-foreground font-semibold'
                        : 'bg-muted/60 text-muted-foreground hover:bg-muted hover:text-foreground'
                    }`}
                  >
                    {mat}
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Lista de Historial */}
          <ScrollArea className="flex-1 pr-1">
            <div className="text-[11px] font-semibold text-muted-foreground uppercase tracking-wider mb-2">
              Consultas Recientes
            </div>
            {sessions.length === 0 ? (
              <p className="text-xs text-muted-foreground py-4">No hay consultas guardadas.</p>
            ) : (
              <div className="space-y-1">
                {sessions.map((session) => (
                  <ChatItemRow
                    key={session.id}
                    session={session}
                    isActive={session.id === activeSessionId}
                    onSelect={() => {
                      onSelectSession(session.id)
                      onClose()
                    }}
                    onDelete={() => onDeleteSession(session.id)}
                  />
                ))}
              </div>
            )}
          </ScrollArea>

          {/* Pie con Selector de Temas */}
          <div className="pt-3 border-t border-border mt-auto space-y-2.5">
            <div className="px-0.5">
              <ThemeSelector compact={false} />
            </div>

            {sessions.length > 0 && (
              <Button
                variant="outline"
                size="sm"
                onClick={() => {
                  onClearAll()
                  onClose()
                }}
                className="w-full text-xs text-destructive hover:bg-destructive/10 border-destructive/30 cursor-pointer"
              >
                Borrar todo el historial
              </Button>
            )}
          </div>
        </div>
      </DialogPortal>
    </Dialog>
  )
}

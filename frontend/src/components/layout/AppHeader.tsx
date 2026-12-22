import React from 'react'
import { Plus, Menu, PanelLeft, Sparkles } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { ThemeToggle } from '@/components/theme-toggle'

interface AppHeaderProps {
  onNewChat: () => void
  onToggleSidebar?: () => void
  onOpenMobileNav?: () => void
  isSidebarOpen?: boolean
  hasActiveSession?: boolean
}

export const AppHeader: React.FC<AppHeaderProps> = ({
  onNewChat,
  onToggleSidebar,
  onOpenMobileNav,
  isSidebarOpen = true,
  hasActiveSession = false,
}) => {
  return (
    <header className="sticky top-0 z-30 flex h-14 w-full items-center justify-between border-b border-border bg-background/80 px-4 backdrop-blur-md transition-all">
      {/* Izquierda: Menú / Marca */}
      <div className="flex items-center gap-2 sm:gap-3">
        {/* Toggle para móvil */}
        <Button
          variant="ghost"
          size="icon"
          onClick={onOpenMobileNav}
          className="md:hidden h-9 w-9 text-muted-foreground hover:text-foreground"
          aria-label="Abrir menú"
        >
          <Menu className="h-5 w-5" />
        </Button>

        {/* Toggle para escritorio */}
        <Button
          variant="ghost"
          size="icon"
          onClick={onToggleSidebar}
          className="hidden md:inline-flex h-8 w-8 text-muted-foreground hover:text-foreground"
          title={isSidebarOpen ? 'Ocultar historial' : 'Mostrar historial'}
        >
          <PanelLeft className="h-4 w-4" />
        </Button>

        {/* Logo de AFIRUIS */}
        <div
          onClick={onNewChat}
          className="flex items-center gap-2 cursor-pointer select-none group"
        >
          <div className="flex h-8 w-8 items-center justify-center rounded-lg overflow-hidden border border-border/80 bg-card shadow-xs group-hover:ring-2 group-hover:ring-primary/20 transition-all shrink-0">
            <img
              src="/logo.jpg"
              alt="Logo AFIRUIS"
              className="h-full w-full object-cover"
              onError={(e) => {
                // Fallback si la imagen no carga
                e.currentTarget.style.display = 'none'
              }}
            />
          </div>
          <div className="flex flex-col">
            <span className="font-bold text-sm sm:text-base tracking-tight text-foreground flex items-center gap-1.5">
              AFIRUIS
              <Badge variant="secondary" className="text-[10px] font-semibold px-1.5 py-0 h-4 border border-border/70 hidden sm:inline-flex bg-primary/10 text-primary">
                Bolivia
              </Badge>
            </span>
          </div>
        </div>
      </div>

      {/* Centro: Insignia de Motor IA (Desktop) */}
      <div className="hidden md:flex items-center gap-1 px-2.5 py-1 rounded-full bg-muted/50 text-[11px] text-muted-foreground border border-border/60">
        <Sparkles className="h-3 w-3 text-primary" />
        <span>AFIRUIS Lex Engine</span>
      </div>

      {/* Derecha: Botón Nueva Consulta (en desktop) y Tema */}
      <div className="flex items-center gap-2 shrink-0">
        {hasActiveSession && (
          <Button
            size="sm"
            onClick={onNewChat}
            className="hidden sm:inline-flex h-8 text-xs gap-1 shadow-sm font-medium"
          >
            <Plus className="h-3.5 w-3.5" />
            <span>Nueva Consulta</span>
          </Button>
        )}
        <ThemeToggle />
      </div>
    </header>
  )
}

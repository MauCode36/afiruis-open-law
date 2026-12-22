import React from 'react'
import { X } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { JurisprudenciaViewer } from './JurisprudenciaViewer'

interface ArtifactPanelProps {
  isOpen: boolean
  onClose: () => void
  identificador: string | number | null
}

export const ArtifactPanel: React.FC<ArtifactPanelProps> = ({
  isOpen,
  onClose,
  identificador,
}) => {
  if (!isOpen || !identificador) return null

  return (
    <>
      {/* Backdrop para mobile y tablet cuando aparece sobrepuesto */}
      <div
        className="fixed inset-0 bg-background/60 backdrop-blur-xs z-30 lg:hidden animate-in fade-in duration-200"
        onClick={onClose}
        aria-hidden="true"
      />

      {/* Panel: Sobrepuesto en Mobile/Tablet y En Línea (Side-by-side) en Desktop */}
      <aside className="fixed inset-y-0 right-0 z-40 w-full sm:w-[480px] lg:static lg:z-auto lg:w-[480px] xl:w-[560px] 2xl:w-[620px] shrink-0 bg-card border-l border-border shadow-2xl lg:shadow-none flex flex-col h-full overflow-hidden transition-all duration-300 animate-in slide-in-from-right">
        {/* Cabecera del Panel */}
        <div className="flex h-14 items-center justify-between border-b border-border px-4 bg-muted/20 shrink-0">
          <div className="flex items-center gap-2 min-w-0">
            <div className="flex h-7 w-7 items-center justify-center rounded-lg overflow-hidden border border-border bg-card shrink-0 shadow-2xs">
              <img
                src="/logo.jpg"
                alt="AFIRUIS"
                className="h-full w-full object-cover"
                onError={(e) => {
                  e.currentTarget.style.display = 'none'
                }}
              />
            </div>
            <div className="min-w-0">
              <h3 className="font-bold text-xs sm:text-sm text-foreground truncate">
                Expediente y Resolución Judicial
              </h3>
              <p className="text-[10px] text-muted-foreground truncate">Fuente: Tribunal Supremo de Justicia</p>
            </div>
          </div>
          <Button
            variant="ghost"
            size="icon"
            onClick={onClose}
            className="h-8 w-8 text-muted-foreground hover:text-foreground shrink-0 rounded-full"
            title="Cerrar panel"
          >
            <X className="h-4 w-4" />
          </Button>
        </div>

        {/* Contenido con Scroll */}
        <div className="flex-1 overflow-y-auto custom-scrollbar">
          <JurisprudenciaViewer identificador={identificador} onClose={onClose} />
        </div>
      </aside>
    </>
  )
}


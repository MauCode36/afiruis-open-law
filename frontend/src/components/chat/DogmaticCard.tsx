import React from 'react'
import { Scale, FileText } from 'lucide-react'
import type { AnalisisFallo } from '@/types/jurisprudencia'

interface DogmaticCardProps {
  analisis: AnalisisFallo[]
  onOpenArtifact?: (nroResolucion: string) => void
}

export const DogmaticCard: React.FC<DogmaticCardProps> = ({ analisis, onOpenArtifact }) => {
  if (!analisis || analisis.length === 0) return null

  return (
    <div className="my-3 space-y-2.5">
      <div className="flex items-center gap-1.5 text-xs font-semibold text-primary uppercase tracking-wider">
        <Scale className="h-3.5 w-3.5" />
        <span>Descomposición Dogmática de Fallos</span>
      </div>

      <div className="grid grid-cols-1 gap-2.5">
        {analisis.map((item, idx) => (
          <div
            key={idx}
            className="rounded-xl border border-border/80 bg-card/60 p-3 text-xs space-y-2 shadow-2xs"
          >
            {item.nro_resolucion && (
              <div className="flex items-center justify-between border-b border-border/50 pb-1.5">
                <span className="font-bold text-foreground flex items-center gap-1.5">
                  <FileText className="h-3.5 w-3.5 text-primary" />
                  {item.nro_resolucion}
                </span>
                {onOpenArtifact && (
                  <button
                    onClick={() => onOpenArtifact(item.nro_resolucion!)}
                    className="text-[11px] text-primary hover:underline font-medium cursor-pointer"
                  >
                    Ver resolución completa →
                  </button>
                )}
              </div>
            )}

            {item.problema_juridico && (
              <div>
                <span className="font-semibold text-muted-foreground block text-[11px]">
                  Problema Jurídico:
                </span>
                <p className="text-foreground mt-0.5 leading-relaxed">{item.problema_juridico}</p>
              </div>
            )}

            {item.ratio_decidendi && (
              <div className="bg-primary/5 p-2 rounded-lg border-l-2 border-primary">
                <span className="font-semibold text-primary block text-[11px]">
                  Ratio Decidendi (Precedente Vinculante):
                </span>
                <p className="text-foreground mt-0.5 leading-relaxed">{item.ratio_decidendi}</p>
              </div>
            )}

            {item.tesis && (
              <div>
                <span className="font-semibold text-muted-foreground block text-[11px]">Tesis Doctrinal:</span>
                <p className="text-foreground/90 mt-0.5 leading-relaxed">{item.tesis}</p>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}

import React from 'react'
import { Scale, FileText, Landmark, ShieldCheck } from 'lucide-react'
import type { MateriaLegal } from '@/types/jurisprudencia'

interface Suggestion {
  icon: React.ReactNode
  label: string
  query: string
  materia: MateriaLegal
}

const SUGGESTIONS: Suggestion[] = [
  {
    icon: <Scale className="h-4 w-4 text-primary" />,
    label: 'Requisitos de la anticresis',
    query: '¿Cuáles son los requisitos de validez del contrato de anticresis según el Código Civil boliviano?',
    materia: 'Civil',
  },
  {
    icon: <Landmark className="h-4 w-4 text-primary" />,
    label: 'Casación en el fondo',
    query: '¿Cuándo procede el recurso de casación en el fondo según el Código Procesal Civil y fallos del TSJ?',
    materia: 'Civil',
  },
  {
    icon: <FileText className="h-4 w-4 text-primary" />,
    label: 'Prescripción de beneficios sociales',
    query: '¿Cuál es el plazo de prescripción para reclamar beneficios sociales y quinquenio en la Ley General del Trabajo?',
    materia: 'Laboral',
  },
  {
    icon: <ShieldCheck className="h-4 w-4 text-primary" />,
    label: 'Medidas cautelares penales',
    query: '¿Cuáles son los presupuestos para la detención preventiva bajo la Ley 1173 del Código de Procedimiento Penal?',
    materia: 'Penal',
  },
]

interface SuggestionGridProps {
  onSelectSuggestion: (query: string, materia: MateriaLegal) => void
}

export const SuggestionGrid: React.FC<SuggestionGridProps> = ({ onSelectSuggestion }) => {
  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 max-w-2xl w-full mx-auto mt-6">
      {SUGGESTIONS.map((item, idx) => (
        <button
          key={idx}
          onClick={() => onSelectSuggestion(item.query, item.materia)}
          className="flex items-start gap-3 p-3 text-left rounded-xl border border-border bg-card/60 hover:bg-accent/70 hover:border-primary/40 transition-all text-xs group cursor-pointer shadow-2xs"
        >
          <div className="p-2 rounded-lg bg-muted group-hover:bg-primary/10 transition-colors shrink-0">
            {item.icon}
          </div>
          <div className="flex-1 min-w-0">
            <div className="font-semibold text-foreground group-hover:text-primary transition-colors truncate">
              {item.label}
            </div>
            <div className="text-muted-foreground line-clamp-2 mt-0.5 leading-snug">
              {item.query}
            </div>
          </div>
        </button>
      ))}
    </div>
  )
}

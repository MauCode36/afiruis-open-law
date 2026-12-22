import React from 'react'
import { ExternalLink, ShieldCheck, CheckCircle, FileText } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import type { GroundingResult } from '@/types/chat'

interface GroundingBadgesProps {
  grounding?: GroundingResult
  onOpenCitation?: (cita: string) => void
}

export const GroundingBadges: React.FC<GroundingBadgesProps> = ({ grounding, onOpenCitation }) => {
  if (!grounding || (!grounding.verified_citations?.length && !grounding.unverified_citations?.length)) {
    return null
  }

  return (
    <div className="mt-3 pt-2.5 border-t border-border/50 text-xs space-y-2">
      <div className="flex items-center gap-1.5 font-semibold text-muted-foreground text-[11px] uppercase tracking-wider">
        <ShieldCheck className="h-3.5 w-3.5 text-primary" />
        <span>Fuentes Oficiales y Citas Auditadas</span>
        {grounding.grounding_passed && (
          <Badge variant="secondary" className="text-[10px] px-1.5 py-0 h-4 bg-primary/10 text-primary border-primary/20">
            Grounding Verificado
          </Badge>
        )}
      </div>

      <div className="flex flex-wrap gap-1.5">
        {grounding.verified_citations?.map((cit, idx) => (
          <div
            key={idx}
            onClick={() => onOpenCitation?.(cit.cita)}
            className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-card border border-border text-foreground text-[11px] hover:border-primary hover:text-primary transition-all cursor-pointer shadow-2xs group"
          >
            <CheckCircle className="h-3 w-3 text-primary shrink-0" />
            <span className="font-medium">{cit.cita}</span>
            {cit.link ? (
              <a
                href={cit.link}
                target="_blank"
                rel="noreferrer"
                onClick={(e) => e.stopPropagation()}
                className="text-muted-foreground group-hover:text-primary"
                title="Abrir enlace oficial del TSJ/Lexivox"
              >
                <ExternalLink className="h-3 w-3" />
              </a>
            ) : (
              <FileText className="h-3 w-3 text-muted-foreground group-hover:text-primary" />
            )}
          </div>
        ))}
      </div>
    </div>
  )
}

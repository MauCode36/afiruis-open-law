import React, { useState, useEffect } from 'react'
import { ExternalLink, Loader2, AlertCircle, Globe, FileText } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import type { ResolucionJudicial } from '@/types/jurisprudencia'
import { fetchJurisprudenciaContenido, getJurisprudenciaRenderUrl } from '@/services/api'

interface JurisprudenciaViewerProps {
  identificador: string | number
  onClose?: () => void
}

export const JurisprudenciaViewer: React.FC<JurisprudenciaViewerProps> = ({ identificador }) => {
  const [data, setData] = useState<ResolucionJudicial | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  // Vista Web TSJ seleccionada por defecto
  const [viewMode, setViewMode] = useState<'iframe' | 'content'>('iframe')

  useEffect(() => {
    let isMounted = true
    setLoading(true)
    setError(null)

    fetchJurisprudenciaContenido(identificador)
      .then((res) => {
        if (isMounted) {
          setData(res)
          // Si no cuenta con render web disponible, cambiar directamente a fichas y contenido
          const hasWeb = Boolean(
            res.tiene_html || res.html_part || res.link_oficial || res.id_origen || res.nro_resolucion
          )
          if (!hasWeb) {
            setViewMode('content')
          } else {
            setViewMode('iframe')
          }
        }
      })
      .catch((err) => {
        if (isMounted) setError(err.message || 'No se pudo cargar la resolución judicial')
      })
      .finally(() => {
        if (isMounted) setLoading(false)
      })

    return () => {
      isMounted = false
    }
  }, [identificador])

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center p-8 text-center h-64 space-y-3">
        <Loader2 className="h-6 w-6 animate-spin text-primary" />
        <p className="text-xs text-muted-foreground">Cargando resolución del Tribunal Supremo...</p>
      </div>
    )
  }

  if (error || !data) {
    return (
      <div className="p-6 text-center space-y-3">
        <AlertCircle className="h-8 w-8 text-destructive mx-auto" />
        <p className="text-xs font-semibold text-destructive">{error || 'Resolución no encontrada'}</p>
        <p className="text-[11px] text-muted-foreground">
          Identificador consultado: <span className="font-mono">{identificador}</span>
        </p>
      </div>
    )
  }

  return (
    <div className="space-y-4 p-4 text-xs">
      {/* Encabezado del Fallo */}
      <div className="space-y-2 border-b border-border pb-3">
        <div className="flex items-center justify-between gap-2">
          <Badge variant="outline" className="font-bold text-xs bg-primary/10 text-primary border-primary/20">
            {data.tipo_resolucion || 'Auto Supremo'} {data.nro_resolucion}
          </Badge>
          <div className="flex items-center gap-1">
            {data.link_oficial && (
              <Button variant="ghost" size="sm" asChild className="h-7 text-[11px] gap-1 hover:bg-accent text-primary">
                <a href={data.link_oficial} target="_blank" rel="noreferrer">
                  <ExternalLink className="h-3 w-3" />
                  <span>TSJ Oficial</span>
                </a>
              </Button>
            )}
          </div>
        </div>

        {/* Metadatos */}
        <div className="grid grid-cols-2 gap-2 text-[11px] text-muted-foreground bg-muted/30 p-2.5 rounded-lg border border-border/50">
          <div><strong className="text-foreground">Fecha:</strong> {data.fecha_emision || 'N/A'}</div>
          <div><strong className="text-foreground">Materia:</strong> {data.materia || 'Civil'}</div>
          <div><strong className="text-foreground">Sala:</strong> {data.sala || 'N/A'}</div>
          <div><strong className="text-foreground">Magistrado:</strong> {data.magistrado || 'N/A'}</div>
        </div>
      </div>

      {/* Selector de Vista: Vista Web TSJ (por defecto) o Fichas & Contenido */}
      <div className="flex items-center gap-1.5 border-b border-border pb-2">
        <Button
          variant={viewMode === 'iframe' ? 'secondary' : 'ghost'}
          size="sm"
          onClick={() => setViewMode('iframe')}
          className={`h-7 px-2.5 text-[11px] gap-1.5 font-medium transition-all ${
            viewMode === 'iframe' ? 'bg-primary text-primary-foreground hover:bg-primary/90 shadow-xs' : 'text-muted-foreground'
          }`}
        >
          <Globe className="h-3.5 w-3.5" />
          <span>Vista Web TSJ</span>
        </Button>
        <Button
          variant={viewMode === 'content' ? 'secondary' : 'ghost'}
          size="sm"
          onClick={() => setViewMode('content')}
          className={`h-7 px-2.5 text-[11px] gap-1.5 font-medium transition-all ${
            viewMode === 'content' ? 'bg-primary text-primary-foreground hover:bg-primary/90 shadow-xs' : 'text-muted-foreground'
          }`}
        >
          <FileText className="h-3.5 w-3.5" />
          <span>Fichas & Contenido</span>
        </Button>
      </div>

      {viewMode === 'iframe' ? (
        <div className="w-full rounded-xl border border-border overflow-hidden bg-card shadow-2xs">
          <iframe
            src={getJurisprudenciaRenderUrl(identificador)}
            title="Vista Web Resolución TSJ"
            className="w-full h-[600px] lg:h-[calc(100vh-14rem)] bg-card"
          />
        </div>
      ) : (
        <div className="space-y-4">
          {/* Fichas Doctrinales */}
          {data.fichas && data.fichas.length > 0 && (
            <div className="space-y-2">
              <h4 className="font-bold text-foreground text-xs uppercase tracking-wider">
                Fichas Doctrinales ({data.fichas.length})
              </h4>
              {data.fichas.map((ficha, idx) => (
                <div key={idx} className="p-2.5 rounded-lg border border-border bg-card/70 space-y-1">
                  <div className="font-semibold text-primary">{ficha.descriptor}</div>
                  {ficha.restrictor && (
                    <div className="text-[11px] text-muted-foreground">Restrictor: {ficha.restrictor}</div>
                  )}
                  {ficha.ratio_decidendi && (
                    <div className="text-[11px] text-foreground/90 bg-muted/40 p-1.5 rounded mt-1 leading-relaxed">
                      {ficha.ratio_decidendi}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}

          {/* Cuerpo íntegro o fragmento */}
          <div className="space-y-1">
            <h4 className="font-bold text-foreground text-xs uppercase tracking-wider">
              Contenido de la Resolución
            </h4>
            {data.html_part ? (
              <div
                dangerouslySetInnerHTML={{ __html: data.html_part }}
                className="p-3 rounded-lg border border-border bg-background max-h-[420px] overflow-y-auto leading-relaxed text-[11px] custom-scrollbar"
              />
            ) : (
              <pre className="p-3 rounded-lg border border-border bg-muted/20 max-h-[420px] overflow-y-auto font-mono text-[11px] whitespace-pre-wrap leading-relaxed custom-scrollbar">
                {data.plain_text || data.markdown || 'Sin contenido de texto disponible.'}
              </pre>
            )}
          </div>
        </div>
      )}
    </div>
  )
}


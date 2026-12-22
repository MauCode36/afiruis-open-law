export interface FichaDoctrinal {
  numero_ficha: number
  descriptor: string
  restrictor?: string | null
  tipo_jurisprudencia?: string | null
  ratio_decidendi?: string | null
  maxima?: string | null
}

export interface AnalisisFallo {
  nro_resolucion?: string
  problema_juridico?: string
  ratio_decidendi?: string
  tesis?: string
  criterio_relevante?: string
  normas_aplicadas?: string[]
}

export interface ResolucionJudicial {
  id: number | string
  id_origen?: number
  resolucion_db_id?: number
  nro_resolucion: string
  tipo_resolucion?: string
  fecha_emision?: string
  sala?: string
  materia?: string
  departamento?: string
  forma_resolucion?: string
  magistrado?: string
  tiene_html?: boolean
  contenido_tipo?: string
  html_part?: string
  plain_text?: string
  markdown?: string
  num_fichas?: number
  fichas?: FichaDoctrinal[]
  link_oficial?: string
}

export interface LeyItem {
  id?: string | number
  titulo: string
  numero?: string
  articulo?: string
  contenido?: string
  fuente?: string
  url?: string
}

export type MateriaLegal = 
  | 'Automático'
  | 'General'
  | 'Civil'
  | 'Penal'
  | 'Laboral'
  | 'Constitucional'
  | 'Comercial'
  | 'Familia'
  | 'Administrativo'

export const MATERIAS_LEGALES: MateriaLegal[] = [
  'Automático',
  'Civil',
  'Penal',
  'Laboral',
  'Constitucional',
  'Comercial',
  'Familia',
  'Administrativo',
  'General',
]

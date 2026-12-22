import type { MateriaLegal, ResolucionJudicial, LeyItem, AnalisisFallo } from './jurisprudencia'

export interface AgentStep {
  node: string
  message: string
  timestamp: number
  status: 'running' | 'completed' | 'error'
  detail?: string
}

export interface VerifiedCitation {
  cita: string
  estado: string
  link?: string
  tipo?: string
}

export interface GroundingResult {
  grounding_passed: boolean
  verified_citations?: VerifiedCitation[]
  unverified_citations?: string[]
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  timestamp: number
  materia?: MateriaLegal
  steps?: AgentStep[]
  routing?: string[]
  jurisprudencia?: ResolucionJudicial[]
  leyes?: LeyItem[]
  analisisEstructurado?: AnalisisFallo[]
  grounding?: GroundingResult
  isStreaming?: boolean
  error?: string
  executionTime?: number
}

export interface ChatSession {
  id: string
  title: string
  materia: MateriaLegal
  createdAt: number
  updatedAt: number
  messages: ChatMessage[]
}

export interface StreamPayload {
  query: string
  session_id?: string
  materia?: MateriaLegal
}

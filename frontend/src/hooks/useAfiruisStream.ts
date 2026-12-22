import { useState, useCallback, useRef } from 'react'
import type { ChatMessage, AgentStep, GroundingResult } from '@/types/chat'
import type { MateriaLegal, ResolucionJudicial, LeyItem, AnalisisFallo } from '@/types/jurisprudencia'
import { API_BASE_URL } from '@/services/api'

interface StreamOptions {
  onMessageUpdate: (message: ChatMessage, sessionId?: string) => void
  onSessionIdReceived?: (sessionId: string) => void
  onCompleted?: (finalMessage: ChatMessage, sessionId?: string) => void
}

export function useAfiruisStream({ onMessageUpdate, onSessionIdReceived, onCompleted }: StreamOptions) {
  const [isStreaming, setIsStreaming] = useState(false)
  const [activeStep, setActiveStep] = useState<string | null>(null)
  const abortControllerRef = useRef<AbortController | null>(null)

  const stopStreaming = useCallback(() => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort()
      abortControllerRef.current = null
    }
    setIsStreaming(false)
    setActiveStep(null)
  }, [])

  const startStream = useCallback(
    async (query: string, sessionId?: string, materia: MateriaLegal = 'Automático') => {
      stopStreaming()

      const controller = new AbortController()
      abortControllerRef.current = controller
      setIsStreaming(true)

      let currentSessionId = sessionId
      const assistantMsgId = `asst-${Date.now()}`
      let currentContent = ''
      const steps: AgentStep[] = []
      let routing: string[] = []
      let jurisprudencia: ResolucionJudicial[] = []
      let leyes: LeyItem[] = []
      let analisisEstructurado: AnalisisFallo[] = []
      let grounding: GroundingResult | undefined

      const updateMessage = (error?: string) => {
        const msg: ChatMessage = {
          id: assistantMsgId,
          role: 'assistant',
          content: currentContent,
          timestamp: Date.now(),
          materia,
          steps: [...steps],
          routing: [...routing],
          jurisprudencia: [...jurisprudencia],
          leyes: [...leyes],
          analisisEstructurado: [...analisisEstructurado],
          grounding,
          isStreaming: true,
          error,
        }
        onMessageUpdate(msg, currentSessionId)
        return msg
      }

      try {
        const materiaParam = materia === 'Automático' ? 'General' : materia
        const response = await fetch(`${API_BASE_URL}/api/v1/chat/stream`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ query, session_id: sessionId, materia: materiaParam }),
          signal: controller.signal,
        })

        if (!response.ok) {
          throw new Error(`Error en el servidor (${response.status}): ${response.statusText}`)
        }

        if (!response.body) {
          throw new Error('La respuesta del servidor no tiene cuerpo de datos (ReadableStream).')
        }

        const reader = response.body.getReader()
        const decoder = new TextDecoder('utf-8')
        let buffer = ''

        while (true) {
          const { done, value } = await reader.read()
          if (done) break

          buffer += decoder.decode(value, { stream: true })
          const blocks = buffer.split('\n\n')
          buffer = blocks.pop() || ''

          for (const block of blocks) {
            if (!block.trim()) continue
            let eventType = 'message'
            let rawData = ''

            for (const line of block.split('\n')) {
              if (line.startsWith('event: ')) eventType = line.slice(7).trim()
              else if (line.startsWith('data: ')) rawData = line.slice(6).trim()
            }

            if (!rawData) continue

            try {
              const data = JSON.parse(rawData)

              switch (eventType) {
                case 'session':
                  if (data.session_id) {
                    currentSessionId = data.session_id
                    if (onSessionIdReceived) {
                      onSessionIdReceived(data.session_id)
                    }
                  }
                  break

                case 'status':
                  setActiveStep(data.message || data.node)
                  steps.push({
                    node: data.node || 'status',
                    message: data.message || '',
                    timestamp: data.timestamp || Date.now(),
                    status: 'completed',
                  })
                  updateMessage()
                  break

                case 'routing':
                  if (Array.isArray(data.selected_nodes)) {
                    routing = data.selected_nodes
                    updateMessage()
                  }
                  break

                case 'data':
                  if (data.type === 'jurisprudencia' && Array.isArray(data.payload)) {
                    jurisprudencia = data.payload
                  } else if (data.type === 'leyes' && Array.isArray(data.payload)) {
                    leyes = data.payload
                  } else if (data.type === 'analisis_estructurado' && Array.isArray(data.payload)) {
                    analisisEstructurado = data.payload
                  }
                  updateMessage()
                  break

                case 'token':
                  if (data.token) {
                    currentContent += data.token
                    updateMessage()
                  }
                  break

                case 'grounding':
                  grounding = {
                    grounding_passed: Boolean(data.grounding_passed),
                    verified_citations: data.verified_citations,
                    unverified_citations: data.unverified_citations,
                  }
                  updateMessage()
                  break

                case 'done':
                  if (data.final_answer && !currentContent) {
                    currentContent = data.final_answer
                  }
                  break

                case 'error':
                  updateMessage(data.message || data.error || 'Error desconocido')
                  break
              }
            } catch (err) {
              console.warn('Error al parsear fragmento SSE:', err, rawData)
            }
          }
        }

        const finalMsg: ChatMessage = {
          id: assistantMsgId,
          role: 'assistant',
          content: currentContent,
          timestamp: Date.now(),
          materia,
          steps,
          routing,
          jurisprudencia,
          leyes,
          analisisEstructurado,
          grounding,
          isStreaming: false,
        }
        onMessageUpdate(finalMsg, currentSessionId)
        onCompleted?.(finalMsg, currentSessionId)
      } catch (err: unknown) {
        if ((err as Error)?.name === 'AbortError') {
          console.log('Stream cancelado por el usuario')
          return
        }
        const errorMsg = (err as Error)?.message || 'No se pudo conectar con el motor de IA AFIRUIS'
        const errorChatMessage = updateMessage(errorMsg)
        onCompleted?.({ ...errorChatMessage, isStreaming: false }, currentSessionId)
      } finally {
        setIsStreaming(false)
        setActiveStep(null)
        abortControllerRef.current = null
      }
    },
    [onMessageUpdate, onSessionIdReceived, onCompleted, stopStreaming]
  )

  return {
    isStreaming,
    activeStep,
    startStream,
    stopStreaming,
  }
}

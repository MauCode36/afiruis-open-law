import { useState, useEffect, useCallback } from 'react'
import type { ChatSession, ChatMessage } from '@/types/chat'
import type { MateriaLegal } from '@/types/jurisprudencia'
import {
  loadSessionsFromStorage,
  saveSessionsToStorage,
  loadActiveSessionId,
  saveActiveSessionId,
  loadStoredMateria,
  saveStoredMateria,
} from '@/services/storage'

export function useSessions() {
  const [sessions, setSessions] = useState<ChatSession[]>(() => loadSessionsFromStorage())
  const [activeSessionId, setActiveSessionId] = useState<string | null>(() => loadActiveSessionId())
  const [selectedMateria, setSelectedMateriaState] = useState<MateriaLegal>(() => loadStoredMateria())

  useEffect(() => {
    saveSessionsToStorage(sessions)
  }, [sessions])

  useEffect(() => {
    saveActiveSessionId(activeSessionId)
  }, [activeSessionId])

  const setSelectedMateria = useCallback((materia: MateriaLegal) => {
    setSelectedMateriaState(materia)
    saveStoredMateria(materia)
  }, [])

  const activeSession = sessions.find((s) => s.id === activeSessionId) || null

  const createNewSession = useCallback((materia: MateriaLegal = selectedMateria): ChatSession => {
    const newSession: ChatSession = {
      id: `session_${Date.now()}_${Math.random().toString(36).substring(2, 7)}`,
      title: 'Nueva Consulta Legal',
      materia,
      createdAt: Date.now(),
      updatedAt: Date.now(),
      messages: [],
    }

    setSessions((prev) => [newSession, ...prev])
    setActiveSessionId(newSession.id)
    saveActiveSessionId(newSession.id)
    return newSession
  }, [selectedMateria])

  const selectSession = useCallback((id: string) => {
    setActiveSessionId(id)
    saveActiveSessionId(id)
  }, [])

  const deleteSession = useCallback((id: string) => {
    setSessions((prev) => prev.filter((s) => s.id !== id))
    setActiveSessionId((prevActive) => (prevActive === id ? null : prevActive))
  }, [])

  const clearAllSessions = useCallback(() => {
    setSessions([])
    setActiveSessionId(null)
    saveActiveSessionId(null)
  }, [])

  const updateMessageInSession = useCallback((message: ChatMessage, targetSessionId?: string) => {
    setSessions((prev) => {
      const targetId = targetSessionId || loadActiveSessionId() || (prev.length > 0 ? prev[0].id : null)
      if (!targetId) return prev

      const targetExists = prev.some((s) => s.id === targetId)
      const baseList: ChatSession[] = targetExists
        ? prev
        : [
            {
              id: targetId,
              title: 'Nueva Consulta Legal',
              materia: message.materia || selectedMateria,
              createdAt: Date.now(),
              updatedAt: Date.now(),
              messages: [],
            },
            ...prev,
          ]

      return baseList.map((s) => {
        if (s.id !== targetId) return s

        const existingIndex = s.messages.findIndex((m) => m.id === message.id)
        let newMessages: ChatMessage[]

        if (existingIndex >= 0) {
          newMessages = [...s.messages]
          newMessages[existingIndex] = message
        } else {
          newMessages = [...s.messages, message]
        }

        // Auto-actualizar título con la primera pregunta del usuario si el título es el genérico
        let updatedTitle = s.title
        if ((s.title === 'Nueva Consulta Legal' || !s.title) && message.role === 'user') {
          updatedTitle = message.content.slice(0, 45) + (message.content.length > 45 ? '...' : '')
        }

        return {
          ...s,
          title: updatedTitle,
          updatedAt: Date.now(),
          messages: newMessages,
        }
      })
    })
  }, [selectedMateria])

  const resetToZeroState = useCallback(() => {
    setActiveSessionId(null)
  }, [])

  return {
    sessions,
    activeSessionId,
    activeSession,
    selectedMateria,
    setSelectedMateria,
    createNewSession,
    selectSession,
    deleteSession,
    clearAllSessions,
    updateMessageInSession,
    resetToZeroState,
  }
}

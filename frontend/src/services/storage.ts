import type { ChatSession } from '@/types/chat'
import type { MateriaLegal } from '@/types/jurisprudencia'

const STORAGE_KEYS = {
  SESSIONS: 'afiruis_sessions_v1',
  ACTIVE_SESSION: 'afiruis_active_session_id',
  MATERIA: 'afiruis_selected_materia',
} as const

export function loadSessionsFromStorage(): ChatSession[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEYS.SESSIONS)
    if (!raw) return []
    const parsed = JSON.parse(raw)
    return Array.isArray(parsed) ? parsed : []
  } catch (err) {
    console.error('Error al cargar sesiones de localStorage:', err)
    return []
  }
}

export function saveSessionsToStorage(sessions: ChatSession[]): void {
  try {
    localStorage.setItem(STORAGE_KEYS.SESSIONS, JSON.stringify(sessions))
  } catch (err) {
    console.error('Error al guardar sesiones en localStorage:', err)
  }
}

export function loadActiveSessionId(): string | null {
  return localStorage.getItem(STORAGE_KEYS.ACTIVE_SESSION)
}

export function saveActiveSessionId(id: string | null): void {
  if (id) {
    localStorage.setItem(STORAGE_KEYS.ACTIVE_SESSION, id)
  } else {
    localStorage.removeItem(STORAGE_KEYS.ACTIVE_SESSION)
  }
}

export function loadStoredMateria(): MateriaLegal {
  const m = localStorage.getItem(STORAGE_KEYS.MATERIA) as MateriaLegal
  return m || 'Automático'
}

export function saveStoredMateria(materia: MateriaLegal): void {
  localStorage.setItem(STORAGE_KEYS.MATERIA, materia)
}

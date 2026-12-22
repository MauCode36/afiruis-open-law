import type { ResolucionJudicial } from '@/types/jurisprudencia'

export const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

export async function fetchJurisprudenciaContenido(identificador: string | number): Promise<ResolucionJudicial> {
  const encodedId = encodeURIComponent(String(identificador))
  const response = await fetch(`${API_BASE_URL}/api/v1/jurisprudencia/contenido/${encodedId}`)
  if (!response.ok) {
    throw new Error(`Error al obtener jurisprudencia: ${response.statusText}`)
  }
  return response.json()
}

export function getJurisprudenciaRenderUrl(identificador: string | number): string {
  const encodedId = encodeURIComponent(String(identificador))
  return `${API_BASE_URL}/api/v1/jurisprudencia/render/${encodedId}`
}

export async function checkApiHealth(): Promise<{ status: string; db_connected?: boolean }> {
  try {
    const response = await fetch(`${API_BASE_URL}/api/v1/health`)
    if (!response.ok) return { status: 'offline' }
    return response.json()
  } catch {
    return { status: 'offline' }
  }
}

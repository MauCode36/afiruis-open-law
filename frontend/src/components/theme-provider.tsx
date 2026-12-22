import { createContext, useContext, useEffect, useState } from 'react'

export type Theme = 'dark' | 'light' | 'system'
export type ThemeMode = Theme
export type ThemeColor = 'obsidian' | 'amber' | 'emerald' | 'burgundy' | 'midnight'

export interface ThemeColorDefinition {
  id: ThemeColor
  name: string
  label: string
  previewColor: string
  darkBg: string
  description: string
  iconLabel: string
}

export const THEME_COLOR_OPTIONS: ThemeColorDefinition[] = [
  {
    id: 'obsidian',
    name: 'Platino',
    label: 'Platino & Carbón',
    previewColor: '#f4f4f5',
    darkBg: '#121215',
    description: 'Minimalismo sobrio y moderno estilo Obsidian',
    iconLabel: '🏛️',
  },
  {
    id: 'amber',
    name: 'Ámbar',
    label: 'Ámbar & Bronce',
    previewColor: '#f59e0b',
    darkBg: '#14110e',
    description: 'Prestigio jurídico, cuero noble y cera dorada',
    iconLabel: '⚖️',
  },
  {
    id: 'emerald',
    name: 'Esmeralda',
    label: 'Esmeralda Suprema',
    previewColor: '#2cd58b',
    darkBg: '#0e1613',
    description: 'Distinción de consejo y biblioteca jurídica',
    iconLabel: '🌲',
  },
  {
    id: 'burgundy',
    name: 'Borgoña',
    label: 'Borgoña Tribunal',
    previewColor: '#f03e6d',
    darkBg: '#181014',
    description: 'Solemnidad consular y terciopelo de corte',
    iconLabel: '🍷',
  },
  {
    id: 'midnight',
    name: 'Zafiro',
    label: 'Zafiro Titanio',
    previewColor: '#6ba1e6',
    darkBg: '#11141a',
    description: 'Titanio sideral desaturado de alta precisión',
    iconLabel: '🌌',
  },
]

type ThemeProviderProps = {
  children: React.ReactNode
  defaultTheme?: ThemeMode
  defaultColor?: ThemeColor
  storageKey?: string
  storageColorKey?: string
}

type ThemeProviderState = {
  theme: ThemeMode
  themeMode: ThemeMode
  themeColor: ThemeColor
  setTheme: (theme: ThemeMode) => void
  setThemeMode: (mode: ThemeMode) => void
  setThemeColor: (color: ThemeColor) => void
  activeThemeOption: ThemeColorDefinition
}

const initialState: ThemeProviderState = {
  theme: 'dark',
  themeMode: 'dark',
  themeColor: 'obsidian',
  setTheme: () => null,
  setThemeMode: () => null,
  setThemeColor: () => null,
  activeThemeOption: THEME_COLOR_OPTIONS[0],
}

const ThemeProviderContext = createContext<ThemeProviderState>(initialState)

export function ThemeProvider({
  children,
  defaultTheme = 'dark',
  defaultColor = 'obsidian',
  storageKey = 'afiruis-ui-theme',
  storageColorKey = 'afiruis-ui-theme-color',
  ...props
}: ThemeProviderProps) {
  const [themeMode, setThemeModeState] = useState<ThemeMode>(
    () => (localStorage.getItem(storageKey) as ThemeMode) || defaultTheme
  )
  const [themeColor, setThemeColorState] = useState<ThemeColor>(
    () => (localStorage.getItem(storageColorKey) as ThemeColor) || defaultColor
  )

  useEffect(() => {
    const root = window.document.documentElement

    // Aplica data-theme
    root.setAttribute('data-theme', themeColor)

    // Aplica clases de light / dark
    root.classList.remove('light', 'dark')

    if (themeMode === 'system') {
      const systemTheme = window.matchMedia('(prefers-color-scheme: dark)').matches
        ? 'dark'
        : 'light'
      root.classList.add(systemTheme)
      return
    }

    root.classList.add(themeMode)
  }, [themeMode, themeColor])

  const activeThemeOption =
    THEME_COLOR_OPTIONS.find((t) => t.id === themeColor) || THEME_COLOR_OPTIONS[0]

  const value = {
    theme: themeMode,
    themeMode,
    themeColor,
    setTheme: (newMode: ThemeMode) => {
      localStorage.setItem(storageKey, newMode)
      setThemeModeState(newMode)
    },
    setThemeMode: (newMode: ThemeMode) => {
      localStorage.setItem(storageKey, newMode)
      setThemeModeState(newMode)
    },
    setThemeColor: (newColor: ThemeColor) => {
      localStorage.setItem(storageColorKey, newColor)
      setThemeColorState(newColor)
    },
    activeThemeOption,
  }

  return (
    <ThemeProviderContext.Provider {...props} value={value}>
      {children}
    </ThemeProviderContext.Provider>
  )
}

export const useTheme = () => {
  const context = useContext(ThemeProviderContext)

  if (context === undefined)
    throw new Error('useTheme must be used within a ThemeProvider')

  return context
}

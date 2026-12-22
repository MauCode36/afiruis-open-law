import React, { useState } from 'react'
import { Sun, Moon, Laptop, Palette, Check } from 'lucide-react'
import { Button } from '@/components/ui/button'
import {
  useTheme,
  THEME_COLOR_OPTIONS,
  type ThemeMode,
} from '@/components/theme-provider'

interface ThemeSelectorProps {
  compact?: boolean
}

export const ThemeSelector: React.FC<ThemeSelectorProps> = ({ compact = false }) => {
  const { themeMode, setThemeMode, themeColor, setThemeColor, activeThemeOption } = useTheme()
  const [showColorPicker, setShowColorPicker] = useState(false)

  const modeButtons: { mode: ThemeMode; icon: React.ReactNode; label: string }[] = [
    { mode: 'dark', icon: <Moon className="h-3.5 w-3.5" />, label: 'Oscuro' },
    { mode: 'light', icon: <Sun className="h-3.5 w-3.5" />, label: 'Claro' },
    { mode: 'system', icon: <Laptop className="h-3.5 w-3.5" />, label: 'Auto' },
  ]

  return (
    <div className="w-full space-y-2 select-none">
      {/* Botón Principal / Resumen de Tema */}
      <div className="flex items-center justify-between gap-1.5 p-1.5 rounded-xl bg-background/60 border border-border/80 text-xs">
        <button
          type="button"
          onClick={() => setShowColorPicker((prev) => !prev)}
          className="flex items-center gap-2 px-2 py-1 rounded-lg hover:bg-accent/80 transition-colors text-left flex-1 min-w-0 cursor-pointer"
          title="Personalizar tema de color"
        >
          <span
            className="h-3.5 w-3.5 rounded-full ring-1 ring-border shrink-0 shadow-xs transition-transform hover:scale-110"
            style={{ backgroundColor: activeThemeOption.previewColor }}
          />
          <div className="flex items-center gap-1.5 min-w-0 truncate">
            <span className="font-semibold text-foreground truncate">
              {activeThemeOption.name}
            </span>
            <span className="text-[10px] text-muted-foreground hidden sm:inline">
              ({activeThemeOption.iconLabel})
            </span>
          </div>
        </button>

        {/* Selector de Modo (Oscuro / Claro / Sistema) */}
        <div className="flex items-center p-0.5 rounded-lg bg-muted/60 border border-border/40 shrink-0">
          {modeButtons.map(({ mode, icon, label }) => {
            const isActive = themeMode === mode
            return (
              <Button
                key={mode}
                variant="ghost"
                size="icon"
                onClick={() => setThemeMode(mode)}
                className={`h-6 w-6 rounded-md p-0 transition-all ${
                  isActive
                    ? 'bg-card text-foreground shadow-xs font-semibold'
                    : 'text-muted-foreground hover:text-foreground hover:bg-transparent'
                }`}
                title={`Modo ${label}`}
                aria-label={`Modo ${label}`}
              >
                {icon}
              </Button>
            )
          })}
        </div>
      </div>

      {/* Selector de Paletas Desplegable / Expandido */}
      {showColorPicker && (
        <div className="p-2.5 rounded-xl bg-card border border-border/90 shadow-lg space-y-2 animate-in fade-in-0 zoom-in-95 duration-200">
          <div className="flex items-center justify-between text-[11px] font-semibold text-muted-foreground px-1 pb-1 border-b border-border/50">
            <div className="flex items-center gap-1.5">
              <Palette className="h-3.5 w-3.5 text-primary" />
              <span>Estilos Jurídicos</span>
            </div>
            <span className="text-[10px] opacity-75">5 temas</span>
          </div>

          <div className="grid grid-cols-1 gap-1 pt-0.5">
            {THEME_COLOR_OPTIONS.map((opt) => {
              const isSelected = themeColor === opt.id
              return (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => setThemeColor(opt.id)}
                  className={`w-full flex items-center justify-between p-2 rounded-lg text-xs text-left cursor-pointer transition-all ${
                    isSelected
                      ? 'bg-primary/10 border border-primary/40 text-foreground font-medium shadow-2xs'
                      : 'hover:bg-accent/60 text-muted-foreground hover:text-foreground border border-transparent'
                  }`}
                >
                  <div className="flex items-center gap-2.5 min-w-0">
                    <span
                      className="h-4 w-4 rounded-full ring-1 ring-border/80 shrink-0 shadow-xs flex items-center justify-center text-[10px]"
                      style={{ backgroundColor: opt.previewColor }}
                    />
                    <div className="min-w-0">
                      <div className="flex items-center gap-1">
                        <span className="font-semibold text-foreground truncate">{opt.label}</span>
                        <span className="text-[11px]">{opt.iconLabel}</span>
                      </div>
                      {!compact && (
                        <p className="text-[10px] text-muted-foreground truncate leading-tight mt-0.5">
                          {opt.description}
                        </p>
                      )}
                    </div>
                  </div>

                  {isSelected && (
                    <Check className="h-3.5 w-3.5 text-primary shrink-0 ml-1.5" />
                  )}
                </button>
              )
            })}
          </div>
        </div>
      )}
    </div>
  )
}

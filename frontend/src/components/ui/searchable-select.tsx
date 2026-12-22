import React, { useState, useRef, useEffect, useMemo } from 'react'
import { Check, ChevronDown, Search, X } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

export interface SearchableSelectOption<T extends string = string> {
  value: T
  label: string
  description?: string
  icon?: React.ReactNode
}

export interface SearchableSelectProps<T extends string = string> {
  options: (SearchableSelectOption<T> | T)[] | readonly T[]
  value: T
  onChange: (value: T) => void
  placeholder?: string
  searchPlaceholder?: string
  title?: string
  triggerIcon?: React.ReactNode
  triggerPrefix?: string
  size?: 'sm' | 'default' | 'lg'
  className?: string
  contentWidth?: string
  align?: 'start' | 'center' | 'end'
  disabled?: boolean
}

export function SearchableSelect<T extends string = string>({
  options,
  value,
  onChange,
  placeholder = 'Seleccionar...',
  searchPlaceholder = 'Buscar...',
  title,
  triggerIcon,
  triggerPrefix,
  size = 'sm',
  className,
  contentWidth = 'w-56',
  align = 'end',
  disabled = false,
}: SearchableSelectProps<T>) {
  const [isOpen, setIsOpen] = useState(false)
  const [search, setSearch] = useState('')
  const containerRef = useRef<HTMLDivElement>(null)
  const searchInputRef = useRef<HTMLInputElement>(null)

  // Normalizar opciones a objetos SearchableSelectOption
  const normalizedOptions = useMemo<SearchableSelectOption<T>[]>(() => {
    return options.map((opt) => {
      if (typeof opt === 'string') {
        return { value: opt as T, label: opt }
      }
      return opt as SearchableSelectOption<T>
    })
  }, [options])

  // Filtrado insensible a acentos/mayúsculas
  const filteredOptions = useMemo(() => {
    if (!search.trim()) return normalizedOptions
    const cleanSearch = search
      .toLowerCase()
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')

    return normalizedOptions.filter((opt) => {
      const cleanLabel = opt.label
        .toLowerCase()
        .normalize('NFD')
        .replace(/[\u0300-\u036f]/g, '')
      return cleanLabel.includes(cleanSearch)
    })
  }, [search, normalizedOptions])

  // Enfocar input al abrir
  useEffect(() => {
    if (isOpen) {
      setTimeout(() => {
        searchInputRef.current?.focus()
      }, 50)
    } else {
      setSearch('')
    }
  }, [isOpen])

  // Cerrar al hacer clic afuera
  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setIsOpen(false)
      }
    }
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setIsOpen(false)
      }
    }

    if (isOpen) {
      document.addEventListener('mousedown', handleClickOutside)
      document.addEventListener('keydown', handleEscape)
    }
    return () => {
      document.removeEventListener('mousedown', handleClickOutside)
      document.removeEventListener('keydown', handleEscape)
    }
  }, [isOpen])

  const selectedOption = normalizedOptions.find((o) => o.value === value)
  const displayLabel = selectedOption ? selectedOption.label : placeholder

  const handleSelect = (val: T) => {
    onChange(val)
    setIsOpen(false)
  }

  const alignmentClass =
    align === 'start'
      ? 'left-0'
      : align === 'center'
      ? 'left-1/2 -translate-x-1/2'
      : 'right-0'

  return (
    <div className="relative inline-block text-left" ref={containerRef}>
      {/* Botón Trigger */}
      <Button
        type="button"
        variant="outline"
        size={size}
        disabled={disabled}
        onClick={() => setIsOpen((prev) => !prev)}
        className={cn(
          'h-7 px-2.5 gap-1.5 text-xs font-medium border-border/80 bg-background/60 hover:bg-accent text-foreground cursor-pointer rounded-full transition-all shadow-xs flex items-center justify-between',
          isOpen && 'ring-2 ring-primary/20 border-primary/50',
          className
        )}
      >
        <div className="flex items-center gap-1.5 min-w-0 truncate">
          {triggerIcon && <span className="shrink-0 text-primary">{triggerIcon}</span>}
          {triggerPrefix && (
            <span className="text-muted-foreground text-[11px] hidden sm:inline">
              {triggerPrefix}
            </span>
          )}
          <span className="font-semibold text-primary truncate max-w-[120px] sm:max-w-[150px]">
            {displayLabel}
          </span>
        </div>
        <ChevronDown
          className={cn(
            'h-3 w-3 text-muted-foreground transition-transform duration-200 shrink-0 ml-1',
            isOpen && 'transform rotate-180 text-foreground'
          )}
        />
      </Button>

      {/* Menú Desplegable con Búsqueda y Scroll */}
      {isOpen && (
        <div
          className={cn(
            'absolute z-50 mt-1.5 rounded-xl border border-border bg-popover text-popover-foreground shadow-xl animate-in fade-in-0 zoom-in-95 duration-150 overflow-hidden flex flex-col',
            contentWidth,
            alignmentClass
          )}
        >
          {/* Título opcional */}
          {title && (
            <div className="px-3 pt-2.5 pb-1 text-[10px] font-semibold uppercase tracking-wider text-muted-foreground border-b border-border/40">
              {title}
            </div>
          )}

          {/* Campo de Búsqueda Integrado */}
          <div className="p-2 border-b border-border/50 bg-muted/20">
            <div className="relative flex items-center">
              <Search className="absolute left-2.5 h-3.5 w-3.5 text-muted-foreground pointer-events-none" />
              <input
                ref={searchInputRef}
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder={searchPlaceholder}
                className="w-full h-8 pl-8 pr-7 text-xs bg-background border border-border/80 rounded-lg text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-1 focus:ring-primary focus:border-primary transition-all"
              />
              {search && (
                <button
                  type="button"
                  onClick={() => setSearch('')}
                  className="absolute right-2 text-muted-foreground hover:text-foreground p-0.5 rounded-full"
                >
                  <X className="h-3 w-3" />
                </button>
              )}
            </div>
          </div>

          {/* Lista con Scroll Habilitado */}
          <div
            className="max-h-48 sm:max-h-52 overflow-y-auto overscroll-contain p-1 focus:outline-none"
            style={{
              scrollbarWidth: 'thin',
              scrollbarColor: 'hsl(var(--muted-foreground) / 0.4) transparent',
            }}
          >
            {filteredOptions.length === 0 ? (
              <div className="py-4 px-3 text-center text-xs text-muted-foreground">
                No se encontraron opciones.
              </div>
            ) : (
              <div className="space-y-0.5">
                {filteredOptions.map((option) => {
                  const isSelected = option.value === value
                  return (
                    <button
                      key={option.value}
                      type="button"
                      onClick={() => handleSelect(option.value)}
                      className={cn(
                        'w-full flex items-center justify-between px-2.5 py-1.5 text-xs rounded-lg cursor-pointer transition-colors text-left font-normal',
                        isSelected
                          ? 'bg-primary/10 text-primary font-medium'
                          : 'text-foreground hover:bg-accent hover:text-accent-foreground'
                      )}
                    >
                      <div className="flex items-center gap-2 truncate">
                        {option.icon && <span className="shrink-0">{option.icon}</span>}
                        <div className="truncate">
                          <div className="truncate">{option.label}</div>
                          {option.description && (
                            <div className="text-[10px] text-muted-foreground truncate">
                              {option.description}
                            </div>
                          )}
                        </div>
                      </div>
                      {isSelected && <Check className="h-3.5 w-3.5 text-primary shrink-0 ml-2" />}
                    </button>
                  )
                })}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}

import { Search, X } from 'lucide-react'
import { useRef, useState } from 'react'

import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { cn } from '@/lib/utils'

/** A search that sits as an icon until wanted, then expands in place into the field, keeping its
 * left edge (DESIGN.md, "Search expand"). It stays open while it holds text, and Escape clears
 * and closes it. */
export function ExpandingSearch({
  value,
  onChange,
  label,
  clearLabel,
  placeholder,
  className,
}: {
  value: string
  onChange: (value: string) => void
  label: string
  clearLabel?: string
  placeholder?: string
  className?: string
}) {
  const [open, setOpen] = useState(false)
  const input = useRef<HTMLInputElement>(null)
  const opener = useRef<HTMLButtonElement>(null)
  const expanded = open || value !== ''
  return (
    <div
      className={cn(
        'relative h-8 shrink-0 transition-[width] duration-200 ease-in-out',
        expanded ? 'w-full sm:w-64' : 'w-8',
        className,
      )}
    >
      <Input
        ref={input}
        type="search"
        aria-label={label}
        placeholder={placeholder}
        value={value}
        tabIndex={expanded ? 0 : -1}
        inert={!expanded}
        onChange={(e) => onChange(e.target.value)}
        onBlur={() => {
          if (value === '') setOpen(false)
        }}
        onKeyDown={(e) => {
          if (e.key !== 'Escape') return
          e.stopPropagation()
          onChange('')
          setOpen(false)
          requestAnimationFrame(() => opener.current?.focus())
        }}
        className={cn(
          'size-full pl-9 transition-opacity duration-150',
          clearLabel && 'pr-9 [&::-webkit-search-cancel-button]:hidden',
          // The icon's padding alone is wider than the closed box, and would stick out of it.
          !expanded && 'pointer-events-none px-0 opacity-0',
        )}
      />
      {clearLabel && value !== '' && (
        <Button
          variant="ghost"
          size="icon-xs"
          aria-label={clearLabel}
          className="absolute top-1/2 right-1.5 -translate-y-1/2"
          onClick={() => {
            onChange('')
            input.current?.focus()
          }}
        >
          <X />
        </Button>
      )}
      {expanded ? (
        <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
      ) : (
        <Button
          ref={opener}
          variant="ghost"
          size="icon"
          aria-label={label}
          aria-expanded={false}
          className="absolute inset-0"
          onClick={() => {
            setOpen(true)
            requestAnimationFrame(() => input.current?.focus())
          }}
        >
          <Search />
        </Button>
      )}
    </div>
  )
}

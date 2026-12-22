import { Toggle } from '@base-ui/react/toggle'
import { ToggleGroup as ToggleGroupPrimitive } from '@base-ui/react/toggle-group'
import { CalendarDays, ChevronsUpDown } from 'lucide-react'
import { type ReactNode, useState } from 'react'

import type { Option } from '@/components/simple-select'
import { Button } from '@/components/ui/button'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { cn } from '@/lib/utils'

/** The app's one way to pick a period (ADR 0034): a button that says the whole period, and a
 * panel with everything that changes it. */
export function PeriodPanel({
  label,
  value,
  note,
  open,
  onOpenChange,
  className,
  children,
}: {
  label: string
  value: string
  /** What the period is compared with, or how its year runs. */
  note?: string
  open?: boolean
  onOpenChange?: (open: boolean) => void
  className?: string
  children: ReactNode
}) {
  return (
    <Popover open={open} onOpenChange={onOpenChange}>
      <PopoverTrigger
        render={
          <Button
            variant="outline"
            aria-label={[label, value, note].filter(Boolean).join(' ')}
            className="tabular-nums"
          />
        }
      >
        <CalendarDays data-icon="inline-start" className="text-muted-foreground" />
        {value}
        {note && <span className="font-normal text-muted-foreground">{note}</span>}
        <ChevronsUpDown data-icon="inline-end" className="size-3.5 text-muted-foreground" />
      </PopoverTrigger>
      <PopoverContent
        align="end"
        aria-label={label}
        className={cn('w-96 max-w-[calc(100vw-2rem)] gap-3 p-3', className)}
      >
        {children}
      </PopoverContent>
    </Popover>
  )
}

/** Calendar year, financial year and the like, across the top of the panel. */
export function PeriodKinds<T extends string>({
  label,
  value,
  kinds,
  onChange,
}: {
  label: string
  value: T
  kinds: { value: T; label: string }[]
  onChange: (kind: T) => void
}) {
  return (
    <ToggleGroup
      aria-label={label}
      variant="outline"
      spacing={0}
      className="w-full"
      value={[value]}
      onValueChange={(next) => {
        const picked = kinds.find((kind) => kind.value === next[0])
        if (picked) onChange(picked.value)
      }}
    >
      {kinds.map((kind) => (
        <ToggleGroupItem key={kind.value} value={kind.value} className="flex-1">
          {kind.label}
        </ToggleGroupItem>
      ))}
    </ToggleGroup>
  )
}

/** Years or months as a grid of buttons; `outlined` marks the compared year apart from the
 * filled period itself. */
export function PeriodGrid({
  label,
  value,
  options,
  onPick,
  outlined,
  columns = 4,
}: {
  label: string
  value: string
  options: (Option & { disabled?: boolean })[]
  onPick: (value: string) => void
  outlined?: boolean
  columns?: 4 | 5
}) {
  return (
    <ToggleGroupPrimitive
      aria-label={label}
      value={[value]}
      onValueChange={(next) => {
        if (next[0]) onPick(next[0])
      }}
      className={cn('grid gap-1', columns === 5 ? 'grid-cols-5' : 'grid-cols-4')}
    >
      {options.map((option) => (
        <Toggle
          key={option.value}
          value={option.value}
          disabled={option.disabled}
          className={cn(
            'h-9 rounded-lg px-1 text-sm font-medium tabular-nums transition-[background-color,scale] outline-none hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50 active:scale-[0.97] disabled:pointer-events-none disabled:opacity-35',
            outlined
              ? 'aria-pressed:text-accent-foreground aria-pressed:ring-1 aria-pressed:ring-primary aria-pressed:ring-inset'
              : 'aria-pressed:bg-primary aria-pressed:text-primary-foreground',
          )}
        >
          {option.label}
        </Toggle>
      ))}
    </ToggleGroupPrimitive>
  )
}

/** A year on its own, with the kinds of year it can be. `options` come newest first. */
export function YearPicker<T extends string>({
  label,
  value,
  options,
  onChange,
  kinds,
}: {
  label: string
  value: string
  options: Option[]
  onChange: (value: string) => void
  kinds?: { value: T; options: { value: T; label: string }[]; onChange: (kind: T) => void }
}) {
  const [open, setOpen] = useState(false)
  return (
    <PeriodPanel
      label={label}
      value={options.find((o) => o.value === value)?.label ?? value}
      open={open}
      onOpenChange={setOpen}
    >
      {kinds && (
        <PeriodKinds
          label={label}
          value={kinds.value}
          kinds={kinds.options}
          onChange={kinds.onChange}
        />
      )}
      <PeriodGrid
        label={label}
        value={value}
        options={options.toReversed()}
        onPick={(next) => {
          onChange(next)
          setOpen(false)
        }}
      />
    </PeriodPanel>
  )
}

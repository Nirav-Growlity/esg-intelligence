import { ArrowLeft, Check, ChevronRight, ListFilter } from 'lucide-react'
import { type KeyboardEvent, type ReactNode, useEffect, useRef, useState } from 'react'
import { useTranslations } from 'use-intl'

import { SimpleSelect } from '@/components/simple-select'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import type { AuditSearch } from '@/lib/audit'

import type { FilterKind } from './filter-options'

// A list this long is quicker to search than to read.
const SEARCHABLE = 10
const ROW =
  'flex min-h-8 w-full items-center gap-2 rounded-md px-2 py-1 text-left text-sm outline-none hover:bg-accent hover:text-accent-foreground focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:ring-inset max-md:min-h-11'

/** One button for every way to narrow a staff log: first what to narrow by, then the value.
 * What is on shows as chips under it (ADR 0039). */
export function AddFilter({
  kinds,
  search,
  onFilter,
}: {
  kinds: FilterKind[]
  search: AuditSearch
  onFilter: (patch: AuditSearch) => void
}) {
  const t = useTranslations('audit')
  const [open, setOpen] = useState(false)
  const [at, setAt] = useState<string | null>(null)
  const [from, setFrom] = useState<string | null>(null)
  const popup = useRef<HTMLDivElement>(null)
  const kind = kinds.find(({ id }) => id === at)

  // Each step puts the keyboard where it is used next, and going back where it came from.
  useEffect(() => {
    if (!open) return
    const target = at ? '[data-first]' : from ? `[data-kind="${from}"]` : null
    if (target) popup.current?.querySelector<HTMLElement>(target)?.focus()
  }, [open, at, from])

  const apply = (patch: AuditSearch, { close = true } = {}) => {
    onFilter(patch)
    if (close) setOpen(false)
  }

  return (
    <Popover
      open={open}
      onOpenChange={setOpen}
      onOpenChangeComplete={(next) => {
        if (next) return
        setAt(null)
        setFrom(null)
      }}
    >
      <PopoverTrigger render={<Button variant="outline" />}>
        <ListFilter data-icon="inline-start" />
        {t('addFilter')}
      </PopoverTrigger>
      <PopoverContent
        ref={popup}
        align="start"
        aria-label={kind?.label ?? t('addFilter')}
        className="max-h-(--available-height) w-72 gap-1 overflow-y-auto p-1.5"
        onKeyDown={moveBetweenRows}
      >
        {kind ? (
          <>
            <Button
              variant="ghost"
              size="sm"
              className="justify-start px-2 text-muted-foreground"
              aria-label={`${t('allFilters')}, ${kind.label}`}
              onClick={() => {
                setFrom(kind.id)
                setAt(null)
              }}
            >
              <ArrowLeft data-icon="inline-start" />
              {kind.label}
            </Button>
            <KindPicker key={kind.id} kind={kind} search={search} onApply={apply} />
          </>
        ) : (
          kinds.map(({ id, label }) => (
            <button
              key={id}
              type="button"
              data-row
              data-kind={id}
              className={ROW}
              onClick={() => setAt(id)}
            >
              <span className="flex-1">{label}</span>
              <ChevronRight aria-hidden className="size-4 text-muted-foreground" />
            </button>
          ))
        )}
      </PopoverContent>
    </Popover>
  )
}

function moveBetweenRows(event: KeyboardEvent<HTMLDivElement>) {
  if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return
  const on = document.activeElement
  // In a typed value or a date the arrows belong to the field.
  if (on instanceof HTMLInputElement && on.type !== 'search') return
  const rows = [...event.currentTarget.querySelectorAll<HTMLElement>('[data-row]')]
  const index = rows.findIndex((row) => row === on)
  const to = event.key === 'ArrowDown' ? index + 1 : index - 1
  event.preventDefault()
  rows.at(Math.min(Math.max(to, 0), rows.length - 1))?.focus()
}

interface PickerProps {
  kind: FilterKind
  search: AuditSearch
  onApply: (patch: AuditSearch, options?: { close?: boolean }) => void
}

function KindPicker({ kind, search, onApply }: PickerProps) {
  const t = useTranslations('audit')
  const month = (value?: string) => value?.slice(0, 7) ?? ''
  switch (kind.key) {
    case 'list':
      return <Choices kind={kind} onApply={onApply} />
    case 'time':
      return (
        <>
          <Choices kind={kind} onApply={onApply} />
          <Range
            type="date"
            label={kind.label}
            from={search.from ?? ''}
            to={search.to ?? ''}
            onFrom={(from) => onApply({ from: from || undefined }, { close: false })}
            onTo={(to) => onApply({ to: to || undefined }, { close: false })}
          />
        </>
      )
    case 'period':
      return (
        <Range
          first
          type="month"
          label={kind.label}
          from={month(search.periodFrom)}
          to={month(search.periodTo)}
          onFrom={(from) =>
            onApply({ periodFrom: from ? `${from}-01` : undefined }, { close: false })
          }
          onTo={(to) => onApply({ periodTo: to ? `${to}-01` : undefined }, { close: false })}
        />
      )
    case 'changedField':
      return (
        <Typed onSubmit={(data) => onApply(kind.pick(text(data, 'value')))}>
          <Input
            data-first
            name="value"
            aria-label={kind.label}
            placeholder={t('changedFieldPlaceholder')}
            defaultValue={kind.value ?? ''}
          />
        </Typed>
      )
    case 'record':
      return <RecordPicker kind={kind} search={search} onApply={onApply} />
  }
}

function Choices({ kind, onApply }: Omit<PickerProps, 'search'>) {
  const t = useTranslations('audit')
  const [query, setQuery] = useState('')
  const searchable = kind.options.length > SEARCHABLE
  const wanted = query.trim().toLowerCase()
  const found = kind.options.filter(({ label }) => label.toLowerCase().includes(wanted))
  if (!kind.options.length) {
    return <p className="px-2 py-3 text-muted-foreground">{t('nothingToPickInRange')}</p>
  }
  return (
    <>
      {searchable && (
        <Input
          data-first
          type="search"
          aria-label={t('typeToSearch')}
          placeholder={t('typeToSearch')}
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === 'Enter' && found.length) onApply(kind.pick(found[0].value))
          }}
        />
      )}
      <ul className="max-h-72 overflow-y-auto overscroll-contain">
        {found.map(({ value, label }, index) => (
          <li key={value}>
            <button
              type="button"
              data-row
              data-first={(!searchable && index === 0) || undefined}
              aria-current={value === kind.value ? 'true' : undefined}
              className={ROW}
              onClick={() => onApply(kind.pick(value))}
            >
              <span className="min-w-0 flex-1 [overflow-wrap:anywhere]">{label}</span>
              {value === kind.value && <Check aria-hidden className="size-4 shrink-0" />}
            </button>
          </li>
        ))}
        {!found.length && <li className="px-2 py-3 text-muted-foreground">{t('noMatches')}</li>}
      </ul>
    </>
  )
}

function Range({
  first,
  type,
  label,
  from,
  to,
  onFrom,
  onTo,
}: {
  first?: boolean
  type: 'date' | 'month'
  label: string
  from: string
  to: string
  onFrom: (value: string) => void
  onTo: (value: string) => void
}) {
  const t = useTranslations('audit')
  return (
    <div className="grid gap-2 border-t p-2 first-of-type:border-t-0">
      {(['from', 'to'] as const).map((end) => (
        <Label key={end} className="grid gap-1.5 text-sm">
          {t(end)}
          <Input
            type={type}
            data-first={(first && end === 'from') || undefined}
            aria-label={`${label}: ${t(end)}`}
            value={end === 'from' ? from : to}
            onChange={(event) => (end === 'from' ? onFrom : onTo)(event.target.value)}
          />
        </Label>
      ))}
    </div>
  )
}

const text = (data: FormData, name: string) => {
  const value = data.get(name)
  return typeof value === 'string' ? value.trim() : ''
}

function Typed({
  onSubmit,
  children,
}: {
  onSubmit: (data: FormData) => void
  children: ReactNode
}) {
  const t = useTranslations('audit')
  return (
    <form
      className="grid gap-2 p-2"
      onSubmit={(event) => {
        event.preventDefault()
        onSubmit(new FormData(event.currentTarget))
      }}
    >
      {children}
      <Button type="submit" size="sm" className="justify-self-end">
        {t('apply')}
      </Button>
    </form>
  )
}

function RecordPicker({ kind, search, onApply }: PickerProps) {
  const t = useTranslations('audit')
  const [type, setType] = useState(kind.value ?? '')
  return (
    <Typed
      onSubmit={(data) =>
        onApply({ ...kind.pick(type), objectId: text(data, 'objectId') || undefined })
      }
    >
      <SimpleSelect
        aria-label={kind.label}
        value={type}
        onChange={setType}
        options={[{ value: '', label: t('anyRecordType') }, ...kind.options]}
      />
      <Label className="grid gap-1.5 text-sm">
        {t('recordId')}
        <Input data-first name="objectId" defaultValue={search.objectId ?? ''} />
      </Label>
    </Typed>
  )
}

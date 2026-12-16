import { Search } from 'lucide-react'
import { type KeyboardEvent, type ReactNode, useId, useMemo, useState } from 'react'
import { useTranslations } from 'use-intl'

import type { Column, Row } from '@/api/generated/model'
import { useFactorText } from '@/components/factors/hooks'
import { TableMessage, TableSkeleton } from '@/components/table-states'
import { Input } from '@/components/ui/input'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { filterFactorRows, isDecimalText, markContextStarts, sameDecimal } from '@/lib/factors'
import { cn } from '@/lib/utils'

export type FactorEdit = { factor: string } | { name: string }

export function FactorSearch({
  value,
  onChange,
  label,
}: {
  value: string
  onChange: (value: string) => void
  label?: string
}) {
  const t = useTranslations('factors')
  return (
    <div className="relative w-full sm:w-72">
      <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
      <Input
        type="search"
        aria-label={label ?? t('searchLabel')}
        placeholder={label ?? t('searchPlaceholder')}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="pl-9"
      />
    </div>
  )
}

/** The rows of one year set: one column per context field, then Unit, Source and Factor.
 * With `onSave`, source names and factors are edited in place. */
export function FactorTable({
  columns,
  rows,
  loading,
  error,
  onSave,
  toolbar,
}: {
  columns: Column[]
  rows: Row[] | undefined
  loading: boolean
  error?: ReactNode
  onSave?: (row: Row, edit: FactorEdit) => Promise<boolean>
  toolbar?: ReactNode
}) {
  const t = useTranslations('factors')
  const factorText = useFactorText()
  const [query, setQuery] = useState('')
  const shown = useMemo(() => filterFactorRows(rows ?? [], query), [rows, query])
  const marked = useMemo(() => markContextStarts(shown), [shown])
  const span = columns.length + 3

  return (
    <div className="grid gap-3">
      <div className="flex flex-wrap items-center gap-3">
        <FactorSearch value={query} onChange={setQuery} />
        {rows && (
          <span className="text-sm text-muted-foreground tabular-nums">
            {t('factorCount', { count: shown.length })}
          </span>
        )}
        {toolbar && <div className="ml-auto flex flex-wrap items-center gap-2">{toolbar}</div>}
      </div>
      <div className="overflow-x-auto rounded-[14px] border bg-card">
        <Table>
          <TableHeader>
            <TableRow className="bg-muted/50 hover:bg-muted/50">
              {columns.map((column) => (
                <TableHead key={column.fieldId}>{column.label}</TableHead>
              ))}
              <TableHead>{t('columns.unit')}</TableHead>
              <TableHead>{t('columns.source')}</TableHead>
              <TableHead className="text-right">{t('columns.factor')}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {loading ? (
              <TableSkeleton columns={span} />
            ) : error ? (
              <TableMessage columns={span}>{error}</TableMessage>
            ) : !marked.length ? (
              <TableMessage columns={span}>
                {query.trim() ? t('emptySearch') : t('empty')}
              </TableMessage>
            ) : (
              marked.map(({ row, first }) => (
                <TableRow
                  key={`${row.contextKey}|${row.unitKey}|${row.sourceKey}`}
                  className={cn(!first && 'border-t-0')}
                >
                  {columns.map((column, index) => (
                    <TableCell
                      key={column.fieldId}
                      className={cn(
                        'max-w-64 align-top whitespace-normal',
                        index === 0 && 'font-medium',
                      )}
                    >
                      {first ? row.context[index] : null}
                    </TableCell>
                  ))}
                  <TableCell className="align-top text-muted-foreground">{row.unitLabel}</TableCell>
                  <TableCell className="min-w-40 align-top">
                    {onSave ? (
                      <EditableCell
                        value={row.name}
                        display={row.name}
                        label={t('edit.nameLabel', { source: row.name || row.sourceKey })}
                        validate={(text) => (text.trim() ? null : t('edit.nameRequired'))}
                        onSave={(text) => onSave(row, { name: text.trim() })}
                      />
                    ) : (
                      row.name
                    )}
                  </TableCell>
                  <TableCell className="text-right align-top tabular-nums">
                    {onSave ? (
                      <EditableCell
                        value={row.factor ?? ''}
                        display={factorText(row.factor)}
                        label={t('edit.factorLabel', { source: row.name || row.sourceKey })}
                        validate={(text) => (isDecimalText(text) ? null : t('edit.invalidNumber'))}
                        onSave={(text) => onSave(row, { factor: text.trim() })}
                        numeric
                      />
                    ) : (
                      factorText(row.factor)
                    )}
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </div>
    </div>
  )
}

/** Click to edit; Enter saves, Escape or leaving the field cancels. */
function EditableCell({
  value,
  display,
  label,
  validate,
  onSave,
  numeric,
}: {
  value: string
  display: string
  label: string
  validate: (text: string) => string | null
  onSave: (text: string) => Promise<boolean>
  numeric?: boolean
}) {
  const [editing, setEditing] = useState(false)
  const [text, setText] = useState(value)
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const errorId = useId()

  const open = () => {
    setText(value)
    setError(null)
    setEditing(true)
  }
  const close = () => {
    setEditing(false)
    setError(null)
  }
  const save = async () => {
    const problem = validate(text)
    if (problem) {
      setError(problem)
      return
    }
    if (text.trim() === value || (numeric && sameDecimal(text, value))) {
      close()
      return
    }
    setSaving(true)
    try {
      if (await onSave(text)) close()
    } finally {
      setSaving(false)
    }
  }
  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === 'Enter') {
      event.preventDefault()
      void save()
    } else if (event.key === 'Escape') {
      event.preventDefault()
      close()
    }
  }

  if (!editing) {
    return (
      <button
        type="button"
        aria-label={label}
        onClick={open}
        className={cn(
          '-mx-2 -my-1 block min-h-7 w-[calc(100%+1rem)] rounded-md px-2 py-1 outline-none',
          'transition-colors hover:bg-muted focus-visible:ring-[3px] focus-visible:ring-ring/50',
          numeric ? 'text-right tabular-nums' : 'text-left',
        )}
      >
        {display}
      </button>
    )
  }

  return (
    <div className="grid gap-1">
      <Input
        // The field opens on a click meant for it, so focus follows.
        autoFocus
        aria-label={label}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? errorId : undefined}
        inputMode={numeric ? 'decimal' : undefined}
        value={text}
        disabled={saving}
        onChange={(e) => {
          setText(e.target.value)
          setError(null)
        }}
        onKeyDown={onKeyDown}
        onBlur={() => !saving && close()}
        className={cn('h-7 min-w-32', numeric && 'text-right tabular-nums')}
      />
      {error && (
        <p id={errorId} role="alert" className="text-left text-xs text-destructive">
          {error}
        </p>
      )}
    </div>
  )
}

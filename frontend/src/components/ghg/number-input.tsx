import { useState } from 'react'

import { Input } from '@/components/ui/input'
import { cn } from '@/lib/utils'
import { asText } from '@/lib/ghg/form-engine'

const parseNumber = (text: string) => {
  const n = Number.parseFloat(text)
  return Number.isNaN(n) ? null : n
}

/** A number box that keeps what is typed ("1." on the way to "1.5") while the form holds the
 * parsed number, or null when empty. */
export function NumberInput({
  id,
  value,
  disabled,
  invalid,
  placeholder,
  className,
  onChange,
}: {
  id: string
  value: unknown
  disabled: boolean
  invalid: boolean
  placeholder?: string
  className?: string
  onChange: (value: number | null) => void
}) {
  const shown = value === null || value === undefined ? '' : asText(value)
  const [draft, setDraft] = useState(shown)
  const [seen, setSeen] = useState(value)
  // A reset or an edit from outside replaces the draft; the draft's own value does not.
  if (value !== seen) {
    setSeen(value)
    if (parseNumber(draft) !== (value ?? null)) setDraft(shown)
  }
  return (
    <Input
      id={id}
      type="number"
      step="any"
      inputMode="decimal"
      value={draft}
      disabled={disabled}
      aria-invalid={invalid || undefined}
      placeholder={placeholder}
      // Today's number box refuses exponents and signs (NumberField.tsx).
      onKeyDown={(event) => {
        if (['e', 'E', '+', '-'].includes(event.key)) event.preventDefault()
      }}
      onPaste={(event) => {
        if (/[eE+-]/.test(event.clipboardData.getData('text'))) event.preventDefault()
      }}
      onChange={(event) => {
        setDraft(event.target.value)
        onChange(parseNumber(event.target.value))
      }}
      className={cn('tabular-nums', className)}
    />
  )
}

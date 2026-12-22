import type { ReactNode } from 'react'

import { useFieldErrorId } from '@/components/ui/field'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { cn } from '@/lib/utils'

export interface Option {
  value: string
  label: string
}

/** A single-choice select over value/label pairs; the trigger shows the label. */
export function SimpleSelect({
  id,
  value,
  onChange,
  options,
  placeholder,
  disabled,
  invalid,
  className,
  icon,
  raised,
  'aria-label': ariaLabel,
}: {
  id?: string
  value: string
  onChange: (value: string) => void
  options: Option[]
  placeholder?: string
  disabled?: boolean
  invalid?: boolean
  className?: string
  icon?: ReactNode
  /** Standing on its own, away from other fields. */
  raised?: boolean
  'aria-label'?: string
}) {
  const errorId = useFieldErrorId()
  const items = Object.fromEntries(options.map((o) => [o.value, o.label]))
  return (
    <Select
      items={items}
      value={value}
      onValueChange={(next) => onChange(next ?? '')}
      disabled={disabled}
    >
      <SelectTrigger
        id={id}
        aria-label={ariaLabel}
        aria-invalid={invalid || undefined}
        aria-describedby={invalid ? errorId : undefined}
        variant={raised ? 'raised' : 'field'}
        className={cn('w-full', className)}
      >
        {icon}
        <SelectValue placeholder={placeholder} />
      </SelectTrigger>
      <SelectContent>
        {options.map((option) => (
          <SelectItem key={option.value} value={option.value}>
            {option.label}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  )
}

import { useTranslations } from 'use-intl'

import {
  Combobox,
  ComboboxChip,
  ComboboxChips,
  ComboboxChipsInput,
  ComboboxClear,
  ComboboxContent,
  ComboboxEmpty,
  ComboboxItem,
  ComboboxList,
  ComboboxSearch,
  ComboboxTrigger,
  ComboboxValue,
  useComboboxAnchor,
} from '@/components/ui/combobox'
import { useFieldErrorId } from '@/components/ui/field'
import { selectTriggerVariants } from '@/components/ui/select'
import type { Option } from '@/components/simple-select'
import { cn } from '@/lib/utils'

/** The button of a searchable list: it shows the choice and opens the list, whose search box
 * does the typing, so the choice itself can't be edited. Inside a `Combobox`. */
export function SearchTrigger({
  id,
  name,
  label,
  placeholder,
  invalid,
  clearable,
  disabled,
  className,
}: {
  id?: string
  /** What it chooses, read out before the choice; for a filter without a visible label. */
  name?: string
  /** The choice as it reads; empty shows the placeholder. */
  label: string
  placeholder?: string
  invalid?: boolean
  clearable?: boolean
  disabled?: boolean
  className?: string
}) {
  const tc = useTranslations('app.common')
  const errorId = useFieldErrorId()
  const clears = clearable && label !== '' && !disabled
  return (
    <div className={cn('relative w-full min-w-0', className)}>
      <ComboboxTrigger
        id={id}
        data-size="default"
        aria-label={name && [...new Set([name, label || placeholder])].join(': ')}
        aria-invalid={invalid || undefined}
        aria-describedby={invalid ? errorId : undefined}
        className={cn(selectTriggerVariants(), 'w-full', clears && 'pr-9')}
      >
        <span className="min-w-0 flex-1 truncate text-left">{label || placeholder}</span>
      </ComboboxTrigger>
      {clears && (
        <ComboboxClear
          aria-label={tc('clear')}
          className="absolute inset-y-0 right-1 my-auto bg-field"
        />
      )}
    </div>
  )
}

/** A single choice from a long list (countries, fuels), found with the search box in the list. */
export function SearchSelect({
  id,
  name,
  value,
  label,
  onChange,
  options,
  placeholder,
  emptyText,
  disabled,
  invalid,
  clearable,
  className,
}: {
  id?: string
  /** What it chooses, for a filter without a visible label. */
  name?: string
  value: string
  /** How the value reads when the list doesn't offer it. */
  label?: string
  onChange: (value: string) => void
  options: Option[]
  placeholder?: string
  emptyText: string
  disabled?: boolean
  invalid?: boolean
  clearable?: boolean
  className?: string
}) {
  const tc = useTranslations('app.common')
  const selected = options.find((option) => option.value === value) ?? null
  return (
    <Combobox<Option>
      autoHighlight
      items={options}
      value={selected}
      onValueChange={(next) => onChange(next?.value ?? '')}
      itemToStringLabel={(option) => option.label}
      isItemEqualToValue={(a, b) => a.value === b.value}
      disabled={disabled}
    >
      <SearchTrigger
        id={id}
        name={name}
        label={selected?.label ?? label ?? ''}
        placeholder={placeholder}
        invalid={invalid}
        clearable={clearable}
        disabled={disabled}
        className={className}
      />
      <ComboboxContent className="min-w-(--anchor-width)">
        <ComboboxSearch aria-label={tc('search')} placeholder={tc('search')} />
        <ComboboxEmpty>{emptyText}</ComboboxEmpty>
        <ComboboxList>
          {(option: Option) => (
            <ComboboxItem key={option.value} value={option}>
              {option.label}
            </ComboboxItem>
          )}
        </ComboboxList>
      </ComboboxContent>
    </Combobox>
  )
}

/** Several choices from a list (a user's sites), shown as removable chips. */
export function MultiSearchSelect({
  id,
  value,
  onChange,
  options,
  placeholder,
  emptyText,
  invalid,
  'aria-label': ariaLabel,
}: {
  id?: string
  value: string[]
  onChange: (value: string[]) => void
  options: Option[]
  placeholder?: string
  emptyText: string
  invalid?: boolean
  'aria-label'?: string
}) {
  const errorId = useFieldErrorId()
  const anchor = useComboboxAnchor()
  const selected = options.filter((option) => value.includes(option.value))
  return (
    <Combobox<Option, true>
      multiple
      items={options}
      value={selected}
      onValueChange={(next, details) => {
        // Escape means leave, so it goes on to the dialog around it instead of emptying the list.
        if (details.reason === 'escape-key') {
          details.cancel()
          details.allowPropagation()
          return
        }
        onChange(next.map((option) => option.value))
      }}
      itemToStringLabel={(option) => option.label}
      isItemEqualToValue={(a, b) => a.value === b.value}
    >
      <ComboboxChips ref={anchor} className="w-full">
        <ComboboxValue>
          {(chosen: Option[]) => (
            <>
              {chosen.map((option) => (
                <ComboboxChip key={option.value}>{option.label}</ComboboxChip>
              ))}
              <ComboboxChipsInput
                id={id}
                aria-label={ariaLabel}
                placeholder={chosen.length ? undefined : placeholder}
                aria-invalid={invalid || undefined}
                aria-describedby={invalid ? errorId : undefined}
              />
            </>
          )}
        </ComboboxValue>
      </ComboboxChips>
      <ComboboxContent anchor={anchor}>
        <ComboboxEmpty>{emptyText}</ComboboxEmpty>
        <ComboboxList>
          {(option: Option) => (
            <ComboboxItem key={option.value} value={option}>
              {option.label}
            </ComboboxItem>
          )}
        </ComboboxList>
      </ComboboxContent>
    </Combobox>
  )
}

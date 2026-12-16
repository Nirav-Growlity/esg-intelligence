import {
  Combobox,
  ComboboxChip,
  ComboboxChips,
  ComboboxChipsInput,
  ComboboxContent,
  ComboboxEmpty,
  ComboboxInput,
  ComboboxItem,
  ComboboxList,
  ComboboxValue,
  useComboboxAnchor,
} from '@/components/ui/combobox'
import { useFieldErrorId } from '@/components/ui/field'
import type { Option } from '@/components/simple-select'
import { cn } from '@/lib/utils'

/** A single choice from a long list (countries, states), typed to filter. */
export function SearchSelect({
  id,
  value,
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
  value: string
  onChange: (value: string) => void
  options: Option[]
  placeholder?: string
  emptyText: string
  disabled?: boolean
  invalid?: boolean
  clearable?: boolean
  className?: string
}) {
  const errorId = useFieldErrorId()
  const selected = options.find((option) => option.value === value) ?? null
  return (
    <Combobox<Option>
      items={options}
      value={selected}
      onValueChange={(next) => onChange(next?.value ?? '')}
      itemToStringLabel={(option) => option.label}
      isItemEqualToValue={(a, b) => a.value === b.value}
      disabled={disabled}
    >
      <ComboboxInput
        id={id}
        placeholder={placeholder}
        disabled={disabled}
        showClear={clearable && selected !== null}
        aria-invalid={invalid || undefined}
        aria-describedby={invalid ? errorId : undefined}
        className={cn('w-full', className)}
      />
      <ComboboxContent>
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
      onValueChange={(next) => onChange(next.map((option) => option.value))}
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

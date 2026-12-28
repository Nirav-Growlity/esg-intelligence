import { useTranslations } from 'use-intl'

import { SimpleSelect } from '@/components/simple-select'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { METHODS, type Method } from '@/lib/factors'

export function MethodPicker({
  method,
  onChange,
}: {
  method: Method
  onChange: (method: Method) => void
}) {
  const t = useTranslations('factors')
  return (
    <ToggleGroup
      aria-label={t('method')}
      spacing={0}
      value={[method]}
      onValueChange={(next) => {
        const picked = METHODS.find((m) => m === next[0])
        if (picked) onChange(picked)
      }}
    >
      {METHODS.map((m) => (
        <ToggleGroupItem key={m} value={m} className="px-3">
          {t(`methods.${m}`)}
        </ToggleGroupItem>
      ))}
    </ToggleGroup>
  )
}

export function YearPicker({
  year,
  years,
  onChange,
}: {
  year: number | undefined
  years: readonly number[]
  onChange: (year: number) => void
}) {
  const t = useTranslations('factors')
  return (
    <SimpleSelect
      aria-label={t('year')}
      className="w-28"
      raised
      value={year === undefined ? '' : String(year)}
      onChange={(next) => onChange(Number(next))}
      disabled={!years.length}
      options={years.map((y) => ({ value: String(y), label: String(y) }))}
    />
  )
}

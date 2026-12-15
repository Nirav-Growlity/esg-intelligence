import { useTranslations } from 'use-intl'

import type { Catalog } from '@/api/generated/model'
import { SimpleSelect } from '@/components/simple-select'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { METHODS, type Method } from '@/lib/factors'

export function FactorFilters({
  method,
  question,
  year,
  catalog,
  onChange,
}: {
  method: Method
  question: string
  year: string
  catalog: Catalog | undefined
  onChange: (next: { method?: Method; question?: string; year?: string }) => void
}) {
  const t = useTranslations('factors')
  return (
    <div className="mb-6 flex flex-wrap items-center gap-3">
      <ToggleGroup
        aria-label={t('method')}
        variant="outline"
        value={[method]}
        onValueChange={(next) => {
          const picked = METHODS.find((m) => m === next[0])
          if (picked) onChange({ method: picked })
        }}
      >
        {METHODS.map((m) => (
          <ToggleGroupItem key={m} value={m} className="px-3">
            {t(`methods.${m}`)}
          </ToggleGroupItem>
        ))}
      </ToggleGroup>
      <SimpleSelect
        aria-label={t('question')}
        className="w-full sm:w-80"
        value={question}
        onChange={(code) => onChange({ question: code })}
        placeholder={t('selectQuestion')}
        disabled={!catalog}
        options={[
          { value: '', label: t('selectQuestion') },
          ...(catalog?.questions ?? []).map((q) => ({
            value: q.code,
            label: t('questionOption', { code: q.code, title: q.title }),
          })),
        ]}
      />
      <SimpleSelect
        aria-label={t('year')}
        className="w-full sm:w-36"
        value={year}
        onChange={(next) => onChange({ year: next })}
        placeholder={t('selectYear')}
        disabled={!catalog}
        options={[
          { value: '', label: t('selectYear') },
          ...(catalog?.years ?? []).map((y) => ({ value: String(y), label: String(y) })),
        ]}
      />
    </div>
  )
}

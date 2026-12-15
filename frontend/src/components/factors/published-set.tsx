import { useTranslations } from 'use-intl'

import { useFactorsSetRows } from '@/api/generated/factors/factors'
import type { SetSummary } from '@/api/generated/model'
import { FactorTable } from '@/components/factors/factor-table'
import { Badge } from '@/components/ui/badge'
import { errorMessage } from '@/lib/errors'
import { useFormatDate } from '@/lib/format'

/** The set the lookup serves for (question, year): on DEFRA it may be an earlier year's. */
export function PublishedSet({
  question,
  year,
  inEffect,
  fromYear,
}: {
  question: string
  year: number
  inEffect: SetSummary | null
  fromYear: number | null
}) {
  const t = useTranslations('factors')
  const tc = useTranslations('app.common')
  const formatDate = useFormatDate()
  const rows = useFactorsSetRows(inEffect?.id ?? '', { query: { enabled: inEffect !== null } })

  return (
    <section aria-labelledby="published-title" className="grid gap-4">
      <div className="grid gap-1">
        <div className="flex flex-wrap items-center gap-2">
          <h2 id="published-title" className="text-base font-semibold">
            {t('setTitle', { question, year })}
          </h2>
          {inEffect && fromYear !== null && fromYear !== year && (
            <Badge variant="outline">{t('fromYear', { year: fromYear })}</Badge>
          )}
          {inEffect && (
            <Badge variant="secondary" className="tabular-nums">
              {t('revision', { revision: inEffect.revision })}
            </Badge>
          )}
        </div>
        {inEffect?.publishedAt && (
          <p className="text-sm text-muted-foreground">
            {inEffect.publishedBy
              ? t('publishedBy', {
                  date: formatDate(inEffect.publishedAt, true),
                  name: inEffect.publishedBy.name,
                })
              : t('publishedAt', { date: formatDate(inEffect.publishedAt, true) })}
          </p>
        )}
      </div>
      <FactorTable
        columns={rows.data?.columns ?? []}
        rows={inEffect ? rows.data?.rows : []}
        loading={inEffect !== null && rows.isPending}
        error={rows.isError ? errorMessage(rows.error, tc('loadFailed')) : undefined}
      />
    </section>
  )
}

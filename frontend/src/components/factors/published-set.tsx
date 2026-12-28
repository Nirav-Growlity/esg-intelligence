import { useTranslations } from 'use-intl'

import { useFactorsSetRows } from '@/api/generated/factors/factors'
import type { SetSummary } from '@/api/generated/model'
import { EmptyState } from '@/components/admin/empty-state'
import { FactorTable } from '@/components/factors/factor-table'
import { Badge } from '@/components/ui/badge'
import { errorMessage } from '@/lib/errors'
import { useFormatDate } from '@/lib/format'

/** The set the lookup serves for (question, year): on DEFRA it may be an earlier year's. */
export function PublishedSet({
  year,
  inEffect,
  fromYear,
}: {
  year: number
  inEffect: SetSummary | null
  fromYear: number | null
}) {
  const t = useTranslations('factors')
  const tc = useTranslations('app.common')
  const formatDate = useFormatDate()
  const rows = useFactorsSetRows(inEffect?.id ?? '', { query: { enabled: inEffect !== null } })

  return (
    <section aria-label={t('overview.published')}>
      {inEffect ? (
        <FactorTable
          columns={rows.data?.columns ?? []}
          rows={rows.data?.rows}
          loading={rows.isPending}
          error={rows.isError ? errorMessage(rows.error, tc('loadFailed')) : undefined}
          about={
            <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm">
              <Badge variant="secondary" className="tabular-nums">
                {t('revision', { revision: inEffect.revision })}
              </Badge>
              {fromYear !== null && fromYear !== year && (
                <Badge variant="outline">{t('fromYear', { year: fromYear })}</Badge>
              )}
              {inEffect.publishedAt && (
                <span className="text-muted-foreground">
                  {inEffect.publishedBy
                    ? t('publishedBy', {
                        date: formatDate(inEffect.publishedAt, true),
                        name: inEffect.publishedBy.name,
                      })
                    : t('publishedAt', { date: formatDate(inEffect.publishedAt, true) })}
                </span>
              )}
            </p>
          }
        />
      ) : (
        <div className="rounded-xl border">
          <EmptyState title={t('noPublished')} />
        </div>
      )}
    </section>
  )
}

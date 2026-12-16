import { Navigate, useNavigate } from '@tanstack/react-router'
import { useFormatter, useTranslations } from 'use-intl'

import { useSitesList } from '@/api/generated/sites/sites'
import { PageHeader } from '@/components/page-header'
import { SimpleSelect } from '@/components/simple-select'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { FIRST_YEAR, queueYear } from '@/lib/approvals/queue'
import type { QueueSearch } from '@/lib/approvals/routing'
import { useSession } from '@/lib/session'

import { GhgQueue } from './ghg-queue'

/** The page around the queue: year and month, and the site. A missing or unknown site falls
 * back to the first the admin reaches. */
export function GhgApprovalPage({ siteId, search }: { siteId?: string; search: QueueSearch }) {
  const t = useTranslations('approvals.ghg')
  const format = useFormatter()
  const session = useSession()
  const navigate = useNavigate()
  const thisYear = new Date().getFullYear()
  const year = queueYear(search.year, thisYear)
  const month = search.month ?? null
  const enabled = session.org?.makerCheckerEnabled ?? false
  const sites = useSitesList(undefined, { query: { enabled } })
  const items = sites.data?.items ?? []
  const site = items.find((s) => s.id === siteId)
  const first = items.at(0)

  if (enabled && sites.data && !site && first) {
    return (
      <Navigate
        to="/approval/ghg-emission/$siteId"
        params={{ siteId: first.id }}
        search={search}
        replace
      />
    )
  }

  const lastMonth = year === thisYear ? new Date().getMonth() + 1 : 12
  const go = (next: QueueSearch) =>
    void navigate({
      to: site ? '/approval/ghg-emission/$siteId' : '/approval/ghg-emission',
      params: site ? { siteId: site.id } : {},
      search: next,
    })

  return (
    <>
      <PageHeader
        title={t('title')}
        actions={
          <>
            <SimpleSelect
              aria-label={t('year')}
              className="w-28"
              value={String(year)}
              onChange={(next) => go({ year: Number(next), month: search.month })}
              options={Array.from({ length: thisYear - FIRST_YEAR + 1 }, (_, i) => {
                const y = String(thisYear - i)
                return { value: y, label: y }
              })}
            />
            <SimpleSelect
              aria-label={t('month')}
              className="w-40"
              value={month === null ? 'all' : String(month)}
              onChange={(next) =>
                go({ year: search.year, month: next === 'all' ? undefined : Number(next) })
              }
              options={[
                { value: 'all', label: t('allMonths') },
                ...Array.from({ length: lastMonth }, (_, i) => ({
                  value: String(i + 1),
                  label: format.dateTime(new Date(Date.UTC(2020, i, 15)), {
                    month: 'long',
                    timeZone: 'UTC',
                  }),
                })),
              ]}
            />
          </>
        }
      />
      {enabled ? (
        <GhgQueue
          siteId={site?.id ?? null}
          siteName={site?.name ?? t('table.site')}
          period={{ year, month }}
        />
      ) : (
        <Alert>
          <AlertDescription>{t('disabled')}</AlertDescription>
        </Alert>
      )}
    </>
  )
}

import { Navigate, useNavigate } from '@tanstack/react-router'
import { useTranslations } from 'use-intl'

import { useSitesList } from '@/api/generated/sites/sites'
import { PageHeader } from '@/components/page-header'
import { PeriodPicker } from '@/components/period-picker'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { FIRST_YEAR, queueYear } from '@/lib/approvals/queue'
import type { QueueSearch } from '@/lib/approvals/routing'
import { ALL_MONTHS } from '@/lib/period'
import { useSession } from '@/lib/session'

import { GhgQueue } from './ghg-queue'

/** The page around the queue: year and month, and the site. A missing or unknown site falls
 * back to the first the admin reaches. */
export function GhgApprovalPage({ siteId, search }: { siteId?: string; search: QueueSearch }) {
  const t = useTranslations('approvals.ghg')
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
          <PeriodPicker
            month={month === null ? ALL_MONTHS : String(month)}
            year={String(year)}
            firstYear={FIRST_YEAR}
            allMonths={t('allMonths')}
            onChange={(next) =>
              go({
                year: Number(next.year),
                month: next.month === ALL_MONTHS ? undefined : Number(next.month),
              })
            }
          />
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

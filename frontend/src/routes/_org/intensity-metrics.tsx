import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { createFileRoute, redirect, useNavigate } from '@tanstack/react-router'
import { TriangleAlert } from 'lucide-react'
import { useTranslations } from 'use-intl'

import { getIntensityOrgQueryOptions } from '@/api/generated/intensity/intensity'
import { DeadEnd } from '@/components/dead-end'
import { MetricGroups, MetricGroupsSkeleton } from '@/components/intensity/metric-groups'
import { PageHeader } from '@/components/page-header'
import { SimpleSelect } from '@/components/simple-select'
import { Button } from '@/components/ui/button'
import { DASHBOARD_HOME, effectiveState } from '@/lib/access'
import {
  categoryGroups,
  DEFAULT_WASTE,
  type IntensitySearch,
  parseIntensitySearch,
  periodKind,
  SCOPE3_METHODS,
  scope3For,
  yearOptions,
} from '@/lib/intensity/metrics'
import { featuresQuery, loadSession, useSession } from '@/lib/session'

/** Intensity Metrics (intensity.md S1, O2): the whole org for one measurement year. Org admins
 * only; everyone else lands on the GHG dashboard, as today. */
export const Route = createFileRoute('/_org/intensity-metrics')({
  validateSearch: parseIntensitySearch,
  beforeLoad: async ({ context }) => {
    const session = await loadSession(context.queryClient)
    if (session?.user.role !== 'org_admin') throw redirect({ href: DASHBOARD_HOME })
    const features = await context.queryClient.query(featuresQuery)
    if (effectiveState(features, 'ghg.intensity') !== 'enabled') {
      throw redirect({ to: '/feature-unavailable' })
    }
  },
  component: IntensityMetricsPage,
})

function IntensityMetricsPage() {
  const t = useTranslations('intensity')
  const session = useSession()
  const search = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const org = session.org
  const kind = periodKind(search.myear, org?.measurementYear ?? '')
  const year = search.year ?? new Date().getFullYear()
  const waste = search.wasteMethodology ?? DEFAULT_WASTE
  const selection = org?.scope3Selection ?? 'both'
  const scope3 = scope3For(selection, search.scope3Methodology)
  const query = useQuery({
    ...getIntensityOrgQueryOptions({
      year,
      myear: search.myear,
      wasteMethodology: waste,
      scope3Methodology: scope3,
    }),
    placeholderData: keepPreviousData,
  })
  const setSearch = (next: IntensitySearch) =>
    void navigate({ search: (prev) => ({ ...prev, ...next }), replace: true })

  const years = yearOptions(kind === 'fy')
  const yearSelect = (
    <div className="flex items-center gap-2">
      <span className="text-sm text-muted-foreground">{t('reportingYear')}</span>
      <SimpleSelect
        aria-label={t('reportingYear')}
        value={String(year)}
        onChange={(value) => setSearch({ year: Number(value) })}
        options={years}
        className="w-32"
      />
    </div>
  )
  const scope3Select =
    selection === 'both' ? (
      <SimpleSelect
        aria-label={t('scope3Method')}
        value={scope3}
        onChange={(value) => setSearch({ scope3Methodology: value })}
        options={SCOPE3_METHODS.map((m) => ({ value: m, label: t(`scope3Methods.${m}`) }))}
        className="w-40"
      />
    ) : undefined

  const data = query.data
  return (
    <>
      <PageHeader title={t('title')} actions={yearSelect} />
      {org && <p className="-mt-4 mb-6 text-sm text-muted-foreground">{org.companyName}</p>}
      {query.isError && !data ? (
        <DeadEnd
          icon={TriangleAlert}
          title={t('loadFailed')}
          action={
            <Button variant="outline" onClick={() => void query.refetch()}>
              {t('retry')}
            </Button>
          }
        />
      ) : !data ? (
        <MetricGroupsSkeleton />
      ) : (
        <div className="grid gap-4" aria-busy={query.isPlaceholderData}>
          {data.summary.metricsWithData === 0 && (
            <p className="rounded-lg border border-dashed px-4 py-3 text-sm text-muted-foreground">
              {t('noMetrics')}
            </p>
          )}
          <MetricGroups
            groups={categoryGroups(data, { keepWaste: true })}
            wasteMethod={waste}
            onWasteMethod={(value) => setSearch({ wasteMethodology: value })}
            ghgAction={scope3Select}
          />
        </div>
      )}
    </>
  )
}

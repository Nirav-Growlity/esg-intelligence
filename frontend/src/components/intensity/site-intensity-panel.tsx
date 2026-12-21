import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { Flame, Table2 } from 'lucide-react'
import { useState } from 'react'
import { useLocale, useTranslations } from 'use-intl'

import { getIntensitySiteQueryOptions } from '@/api/generated/intensity/intensity'
import { Button, buttonVariants } from '@/components/ui/button'
import { Card, CardAction, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { effectiveState } from '@/lib/access'
import type { Filters } from '@/lib/dashboard/filters'
import { categoryGroups, DEFAULT_WASTE, wholePercent } from '@/lib/intensity/metrics'
import { siteIntensityParams } from '@/lib/intensity/site'
import { useFeatures } from '@/lib/session'

import { MetricGroups, MetricGroupsSkeleton } from './metric-groups'

export interface SiteIntensityPanelProps {
  siteId: string
  filters: Filters
}

/** One site's intensity on the GHG dashboard (ADR 0019, intensity.md S3): the site's emissions
 * over its own operating figures for the dashboard's period. Scope 3 is always GHG Protocol, as
 * today's site view; the waste method is the panel's own choice. */
export function SiteIntensityPanel({ siteId, filters }: SiteIntensityPanelProps) {
  const t = useTranslations('intensity')
  const locale = useLocale()
  const features = useFeatures()
  const [waste, setWaste] = useState<string>(DEFAULT_WASTE)
  const query = useQuery({
    ...getIntensitySiteQueryOptions(siteIntensityParams(siteId, filters, waste)),
    placeholderData: keepPreviousData,
  })
  const data = query.data
  // A waste method without data still lists the categories, so it can be switched back.
  const showsGroups = !!data && (data.summary.metricsWithData > 0 || waste !== DEFAULT_WASTE)
  const showsCv =
    effectiveState(features, 'ghg') === 'enabled' &&
    effectiveState(features, 'dashboards.environment.energy') === 'enabled'

  const links = (
    <div className="flex flex-wrap gap-2">
      <Link
        to="/ghg-emission/$siteId/operating-figures"
        params={{ siteId }}
        className={buttonVariants({ variant: 'outline', size: 'sm' })}
      >
        <Table2 data-icon="inline-start" />
        {t('site.operatingFigures')}
      </Link>
      {showsCv && (
        <Link
          to="/ghg-emission/$siteId/calorific-values"
          params={{ siteId }}
          className={buttonVariants({ variant: 'outline', size: 'sm' })}
        >
          <Flame data-icon="inline-start" />
          {t('site.calorificValues')}
        </Link>
      )}
    </div>
  )

  return (
    <section className="grid gap-3" aria-labelledby="site-intensity-title">
      <Card size="sm">
        {/* On a phone the links go under the title instead of squeezing it. */}
        <CardHeader className="items-center max-sm:flex max-sm:flex-col max-sm:items-stretch max-sm:gap-2">
          <CardTitle>
            <h2 id="site-intensity-title">{t('site.title')}</h2>
          </CardTitle>
          <CardAction>{links}</CardAction>
          {data && (
            <p className="flex flex-wrap gap-x-4 text-sm text-muted-foreground tabular-nums">
              <span>
                {t('site.withData', {
                  count: data.summary.metricsWithData,
                  total: data.summary.totalMetrics,
                })}
              </span>
              <span>
                {t('site.coverage', {
                  percent: wholePercent(data.summary.coveragePercentage, locale),
                })}
              </span>
            </p>
          )}
        </CardHeader>
        {(query.isError || (data && !showsGroups)) && (
          <CardContent>
            {query.isError ? (
              <div className="flex flex-wrap items-center gap-3 text-sm">
                <span className="text-muted-foreground">{t('loadFailed')}</span>
                <Button variant="outline" size="sm" onClick={() => void query.refetch()}>
                  {t('retry')}
                </Button>
              </div>
            ) : (
              <p className="text-sm text-muted-foreground">{t('site.noMetrics')}</p>
            )}
          </CardContent>
        )}
      </Card>
      {!data && !query.isError ? (
        <MetricGroupsSkeleton cards={2} />
      ) : data && showsGroups ? (
        <div aria-busy={query.isPlaceholderData}>
          <MetricGroups
            groups={categoryGroups(data, { keepWaste: true })}
            wasteMethod={waste}
            onWasteMethod={setWaste}
            dense
          />
        </div>
      ) : null}
    </section>
  )
}

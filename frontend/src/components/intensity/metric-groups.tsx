import type { ReactNode } from 'react'
import { useLocale, useTranslations } from 'use-intl'

import type { IntensityMetricOut } from '@/api/generated/model'
import { SimpleSelect } from '@/components/simple-select'
import { Card, CardAction, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import {
  type Category,
  type CategoryGroup,
  formatValue,
  WASTE_METHODS,
} from '@/lib/intensity/metrics'
import { cn } from '@/lib/utils'

/** One category's metrics as a list: name and formula on the left, the ratio and its unit on the
 * right, so values line up down the column. */
function MetricList({ metrics, dense }: { metrics: IntensityMetricOut[]; dense?: boolean }) {
  const locale = useLocale()
  return (
    <ul className="divide-y">
      {metrics.map((metric) => (
        <li
          key={metric.metricName}
          className={cn(
            'grid grid-cols-[minmax(0,1fr)_auto] items-baseline gap-x-4',
            dense ? 'py-2' : 'py-2.5',
          )}
        >
          <div className="min-w-0">
            <p className="text-sm font-medium">{metric.metricName}</p>
            <p className="text-xs text-muted-foreground">{metric.calculation}</p>
          </div>
          <p className="text-right">
            <span className="text-sm font-medium tabular-nums">
              {formatValue(metric.value, locale)}
            </span>
            <span className="block text-xs text-muted-foreground">{metric.unit}</span>
          </p>
        </li>
      ))}
    </ul>
  )
}

/** The categories in today's order, each a card with its count and, where the screen offers
 * one, its method select. */
export function MetricGroups({
  groups,
  wasteMethod,
  onWasteMethod,
  ghgAction,
  dense,
}: {
  groups: CategoryGroup[]
  wasteMethod: string
  onWasteMethod: (method: string) => void
  ghgAction?: ReactNode
  dense?: boolean
}) {
  const t = useTranslations('intensity')
  const action = (category: Category) => {
    if (category === 'GHG') return ghgAction
    if (category !== 'Waste') return null
    return (
      <SimpleSelect
        raised
        aria-label={t('wasteMethod')}
        value={wasteMethod}
        onChange={onWasteMethod}
        options={WASTE_METHODS.map((m) => ({ value: m, label: t(`wasteMethods.${m}`) }))}
        className="w-56"
      />
    )
  }
  return (
    <div className="grid items-start gap-4 lg:grid-cols-2">
      {groups.map(({ category, metrics }) => {
        const control = action(category)
        return (
          <Card
            key={category}
            size="sm"
            className={cn('min-w-0', category === 'GHG' && !dense && 'lg:row-span-3')}
          >
            <CardHeader className="items-center">
              <CardTitle>
                <h2 className="flex items-baseline gap-2">
                  {t(`sections.${category}`)}
                  <span className="text-xs font-normal text-muted-foreground tabular-nums">
                    {t('metricsCount', { count: metrics.length })}
                  </span>
                </h2>
              </CardTitle>
              {control && <CardAction>{control}</CardAction>}
            </CardHeader>
            <CardContent>
              {metrics.length ? (
                <MetricList metrics={metrics} dense={dense} />
              ) : (
                <p className="py-2 text-sm text-muted-foreground">{t('noWasteData')}</p>
              )}
            </CardContent>
          </Card>
        )
      })}
    </div>
  )
}

export function MetricGroupsSkeleton({ cards = 4 }: { cards?: number }) {
  return (
    <div className="grid items-start gap-4 lg:grid-cols-2" aria-hidden>
      {Array.from({ length: cards }, (_, i) => (
        <Card key={i} size="sm" className="gap-3 px-4">
          <Skeleton className="h-5 w-28" />
          {Array.from({ length: 4 }, (_, j) => (
            <div key={j} className="flex justify-between gap-4">
              <div className="grid flex-1 gap-1.5">
                <Skeleton className="h-4 w-3/4" />
                <Skeleton className="h-3 w-1/2" />
              </div>
              <Skeleton className="h-4 w-14" />
            </div>
          ))}
        </Card>
      ))}
    </div>
  )
}

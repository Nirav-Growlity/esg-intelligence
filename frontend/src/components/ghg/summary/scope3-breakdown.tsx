import { useMemo } from 'react'
import { useLocale, useTranslations } from 'use-intl'

import type { DashboardProtocolMethod } from '@/api/generated/model'
import { useChartTheme, scopeTheme } from '@/components/charts/theme'
import { DonutChart } from '@/components/dashboard/scope3-card'
import { Card, CardAction, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { donutColors, donutData } from '@/lib/dashboard/charts'
import { toNumber } from '@/lib/dashboard/format'
import { summaryAmount } from '@/lib/ghg/summary'
import { useStepNames } from '@/lib/ghg/use-step-names'

import { SourceList, type SourceRow } from './source-list'

export interface Scope3Category {
  code: string
  emission: string
  methods?: DashboardProtocolMethod[]
}

/** Scope 3 by DEFRA question or GHG Protocol category: the donut, then every category by size.
 * A GHG Protocol category opens to its methodologies, the one its total counts marked. */
export function Scope3Breakdown({
  title,
  categories,
  total,
  year,
  protocol,
}: {
  title: string
  categories: Scope3Category[]
  total: number
  /** Whose forms name the methodologies. */
  year: number
  protocol: boolean
}) {
  const charts = useTranslations('dashboard.charts')
  const unit = useTranslations('dashboard.kpis')('unit')
  const locale = useLocale()
  const { listName, methodologyName } = useStepNames(year, protocol)
  const base = useChartTheme()
  const theme = useMemo(() => scopeTheme(base, 'scope3'), [base])
  const colors = useMemo(() => donutColors([categories], null, theme), [categories, theme])
  const donut = donutData(categories, listName, theme, colors)
  const rows: SourceRow[] = categories
    .map((category) => ({
      code: category.code,
      name: listName(category.code),
      value: toNumber(category.emission),
      color: colors[category.code] ?? theme.other,
      parts: (category.methods ?? []).map((m) => ({
        key: m.method,
        name: methodologyName(category.code, m.method),
        value: toNumber(m.emission),
        counted: m.picked,
      })),
    }))
    .toSorted((a, b) => b.value - a.value)
  return (
    <Card>
      <CardHeader className="border-b">
        <CardTitle>
          <h2>{title}</h2>
        </CardTitle>
        <CardAction className="flex items-baseline gap-1.5 tabular-nums">
          <span className="font-medium">{summaryAmount(total, locale)}</span>
          <span className="text-xs text-muted-foreground">{unit}</span>
        </CardAction>
      </CardHeader>
      <CardContent className="@container">
        <div className="grid items-start gap-6 @2xl:grid-cols-[minmax(0,16rem)_minmax(0,1fr)]">
          <div className="@2xl:sticky @2xl:top-20">
            <DonutChart data={donut} theme={theme} label={charts('share', { title })} />
          </div>
          <SourceList rows={rows} total={total} />
        </div>
      </CardContent>
    </Card>
  )
}

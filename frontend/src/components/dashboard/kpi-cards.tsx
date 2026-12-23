import { ArrowDownRight, ArrowUpRight } from 'lucide-react'
import { useMemo } from 'react'
import { useTranslations } from 'use-intl'

import type { DashboardPeriod } from '@/api/generated/model'
import { EChart } from '@/components/charts/echart'
import { useChartTheme } from '@/components/charts/theme'
import { Card } from '@/components/ui/card'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { useTweenedNumber } from '@/lib/use-tweened-number'
import { scopeTrends, sparklineOption } from '@/lib/dashboard/charts'
import type { EmissionType } from '@/lib/dashboard/filters'
import { changeRatio, toNumber, useDashboardFormat } from '@/lib/dashboard/format'
import { cn } from '@/lib/utils'

/** The four KPI cards (C8): the total by the shown Scope 3 method, then each scope with its
 * share of that total. The total leads, with the scope split as one bar; with a baseline, each
 * card shows its change against it (ADR 0028). Each scope keeps its own hue, on its dot, its
 * part of the bar and its line of the window's months (ADR 0031). */
export function KpiCards({
  period,
  baseline,
  baselineTitle,
  emissionType,
  selection,
  onEmissionType,
}: {
  period: DashboardPeriod
  /** The baseline period the changes compare to; none on the baseline's own row. */
  baseline?: DashboardPeriod | null
  baselineTitle?: string
  emissionType: EmissionType
  selection: string
  /** Only the current period's total card carries the switch, and only for an org on both. */
  onEmissionType?: (type: EmissionType) => void
}) {
  const t = useTranslations('dashboard.kpis')
  const charts = useTranslations('dashboard.charts')
  const theme = useChartTheme()
  const protocol = emissionType === 'ghg_protocol'
  const figures = (p: DashboardPeriod) => ({
    total: toNumber(protocol ? p.totalProtocol : p.totalDefra),
    scopes: [
      toNumber(p.scope1),
      toNumber(p.scope2),
      toNumber(protocol ? p.scope3Protocol : p.scope3Defra),
    ],
  })
  const now = figures(period)
  const before = baseline ? figures(baseline) : null
  const scope3Title =
    selection === 'both' ? (protocol ? t('scope3GhgProtocol') : t('scope3Defra')) : t('scope3')
  const titles = [t('scope1'), t('scope2'), scope3Title]
  const fills = [theme.scopes.scope1, theme.scopes.scope2, theme.scopes.scope3]
  const trends = useMemo(() => scopeTrends(period, protocol), [period, protocol])
  const compare = (index: number | 'total') =>
    before && baselineTitle
      ? {
          ratio: changeRatio(
            index === 'total' ? now.total : now.scopes[index],
            index === 'total' ? before.total : before.scopes[index],
          ),
          period: baselineTitle,
        }
      : null

  return (
    // By the room the cards have, not the window's: the question list can stand beside them.
    <div className="@container">
      <div className="grid gap-3 @xl:grid-cols-3 @4xl:grid-cols-5">
        <Card size="sm" className="gap-3 px-4 @xl:col-span-3 @4xl:col-span-2">
          <h3 className="text-sm font-medium text-muted-foreground">{t('total')}</h3>
          <TweenedFigure amount={now.total} unit={t('unit')} large />
          <Change change={compare('total')} />
          <SplitBar values={now.scopes} fills={fills} titles={titles} />
          <Sparkline
            values={trends.total}
            color={theme.lead}
            label={charts('trend', { title: t('total') })}
          />
          {onEmissionType && selection === 'both' && (
            <ToggleGroup
              aria-label={t('method')}
              variant="outline"
              size="sm"
              spacing={0}
              className="mt-auto"
              value={[emissionType]}
              onValueChange={(next) => {
                const picked = next[0]
                if (picked === 'defra' || picked === 'ghg_protocol') onEmissionType(picked)
              }}
            >
              <ToggleGroupItem value="defra" className="px-3 text-xs">
                {t('defra')}
              </ToggleGroupItem>
              <ToggleGroupItem value="ghg_protocol" className="px-3 text-xs">
                {t('ghgProtocol')}
              </ToggleGroupItem>
            </ToggleGroup>
          )}
        </Card>
        {titles.map((title, index) => (
          <ScopeCard
            key={title}
            title={title}
            amount={now.scopes[index]}
            total={now.total}
            fill={fills[index]}
            trend={[trends.scope1, trends.scope2, trends.scope3][index]}
            change={compare(index)}
          />
        ))}
      </div>
    </div>
  )
}

function ScopeCard({
  title,
  amount,
  total,
  fill,
  trend,
  change,
}: {
  title: string
  amount: number
  total: number
  fill: string
  trend: number[]
  change: ChangeInfo | null
}) {
  const t = useTranslations('dashboard.kpis')
  const charts = useTranslations('dashboard.charts')
  const format = useDashboardFormat()
  return (
    <Card size="sm" className="gap-2 px-4">
      <h3 className="flex items-center gap-2 text-sm font-medium text-muted-foreground">
        <span
          aria-hidden
          className="size-2 shrink-0 rounded-full"
          style={{ backgroundColor: fill }}
        />
        {title}
      </h3>
      <TweenedFigure amount={amount} unit={t('unit')} />
      <div className="mt-auto grid gap-1">
        <p className="flex items-baseline justify-between gap-2 text-xs">
          <span className="text-muted-foreground">{t('shareOfTotal')}</span>
          <span className="font-medium tabular-nums">{format.share(amount, total)}</span>
        </p>
        <Change change={change} />
      </div>
      <Sparkline values={trend} color={fill} label={charts('trend', { title })} />
    </Card>
  )
}

/** The window's months as one line, oldest first. */
export function Sparkline({
  values,
  color,
  label,
}: {
  values: number[]
  color: string
  label: string
}) {
  const option = useMemo(() => sparklineOption(values, color), [values, color])
  return <EChart option={option} label={label} className="h-12" />
}

/** The scope split of the total in one bar; the shares themselves are on the scope cards. */
export function SplitBar({
  values,
  fills,
  titles,
}: {
  values: number[]
  fills: string[]
  titles: string[]
}) {
  const positive = values.map((v) => Math.max(v, 0))
  const sum = positive.reduce((a, b) => a + b, 0)
  return (
    <div aria-hidden className="flex h-2 gap-0.5 overflow-hidden rounded-full bg-muted">
      {sum > 0 &&
        positive.map((value, index) =>
          value > 0 ? (
            <div
              key={titles[index]}
              title={titles[index]}
              className="h-full transition-[flex-grow] duration-500 ease-out first:rounded-l-full last:rounded-r-full"
              style={{ flexGrow: value / sum, flexBasis: 0, backgroundColor: fills[index] }}
            />
          ) : null,
        )}
    </div>
  )
}

interface ChangeInfo {
  ratio: number | null
  period: string
}

/** The change against the baseline: down is good for emissions, so it reads green. */
export function Change({ change }: { change: ChangeInfo | null }) {
  const t = useTranslations('dashboard.kpis')
  const format = useDashboardFormat()
  if (!change || change.ratio === null) return null
  const { ratio } = change
  const Arrow = ratio < 0 ? ArrowDownRight : ArrowUpRight
  return (
    <p className="flex min-w-0 flex-wrap items-center gap-x-1 text-xs">
      <span
        className={cn(
          'inline-flex items-center gap-0.5 font-medium tabular-nums',
          ratio < 0 ? 'text-success' : ratio > 0 ? 'text-destructive' : 'text-muted-foreground',
        )}
      >
        {ratio !== 0 && <Arrow aria-hidden className="size-3.5" />}
        {format.change(ratio)}
      </span>
      <span className="text-muted-foreground">{t('versus', { period: change.period })}</span>
    </p>
  )
}

/** A KPI figure that moves to its new value when the filters change. */
function TweenedFigure({ amount, unit, large }: { amount: number; unit: string; large?: boolean }) {
  const format = useDashboardFormat()
  const shown = useTweenedNumber(amount)
  return <Figure value={format.kpi(shown)} unit={unit} large={large} />
}

export function Figure({ value, unit, large }: { value: string; unit: string; large?: boolean }) {
  return (
    <p className="flex flex-wrap items-baseline gap-x-1.5">
      <span
        className={cn(
          'font-medium tracking-[-0.01em] tabular-nums',
          large ? 'text-4xl leading-none' : 'text-2xl leading-tight',
        )}
      >
        {value}
      </span>
      <span className="text-xs text-muted-foreground">{unit}</span>
    </p>
  )
}

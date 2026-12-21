import { ArrowDownRight, ArrowUpRight } from 'lucide-react'
import { useTranslations } from 'use-intl'

import type { DashboardPeriod } from '@/api/generated/model'
import { Card } from '@/components/ui/card'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { useTweenedNumber } from '@/lib/use-tweened-number'
import type { EmissionType } from '@/lib/dashboard/filters'
import { changeRatio, toNumber, useDashboardFormat } from '@/lib/dashboard/format'
import { cn } from '@/lib/utils'

// ADR 0028: the largest scope takes the accent, the others neutral steps, in the bar and on
// each scope's dot alike.
const RANK_FILL = ['bg-primary', 'bg-foreground/45', 'bg-foreground/20'] as const

/** The four KPI cards (C8): the total by the shown Scope 3 method, then each scope with its
 * share of that total. The total leads, with the scope split as one bar; with a baseline, each
 * card shows its change against it (ADR 0028). */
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
  const fills = rankFills(now.scopes)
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
    <div className="grid gap-3 sm:grid-cols-3 xl:grid-cols-5">
      <Card size="sm" className="gap-3 px-4 sm:col-span-3 xl:col-span-2">
        <h3 className="text-sm font-medium text-muted-foreground">{t('total')}</h3>
        <TweenedFigure amount={now.total} unit={t('unit')} large />
        <Change change={compare('total')} />
        <SplitBar values={now.scopes} fills={fills} titles={titles} />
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
          change={compare(index)}
        />
      ))}
    </div>
  )
}

function ScopeCard({
  title,
  amount,
  total,
  fill,
  change,
}: {
  title: string
  amount: number
  total: number
  fill: string
  change: ChangeInfo | null
}) {
  const t = useTranslations('dashboard.kpis')
  const format = useDashboardFormat()
  return (
    <Card size="sm" className="gap-2 px-4">
      <h3 className="flex items-center gap-2 text-sm font-medium text-muted-foreground">
        <span aria-hidden className={cn('size-2 shrink-0 rounded-full', fill)} />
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
    </Card>
  )
}

/** Rank fills by value, largest first; equal values keep their order. A scope showing 0 never
 * takes the accent, so an empty period has no lead. */
function rankFills(values: number[]): string[] {
  const faintest = RANK_FILL[RANK_FILL.length - 1]
  const order = values
    .map((value, index) => ({ value, index }))
    .sort((a, b) => b.value - a.value || a.index - b.index)
  const fills: string[] = []
  order.forEach(({ index, value }, rank) => {
    fills[index] = value > 0 ? (RANK_FILL[rank] ?? faintest) : faintest
  })
  return fills
}

/** The scope split of the total in one bar; the shares themselves are on the scope cards. */
function SplitBar({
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
              className={cn(
                'h-full transition-[flex-grow] duration-500 ease-out first:rounded-l-full last:rounded-r-full',
                fills[index],
              )}
              style={{ flexGrow: value / sum, flexBasis: 0 }}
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
function Change({ change }: { change: ChangeInfo | null }) {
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

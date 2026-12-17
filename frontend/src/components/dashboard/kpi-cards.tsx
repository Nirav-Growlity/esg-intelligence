import { useTranslations } from 'use-intl'

import type { DashboardPeriod } from '@/api/generated/model'
import { Card } from '@/components/ui/card'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import type { EmissionType } from '@/lib/dashboard/filters'
import { toNumber, useDashboardFormat } from '@/lib/dashboard/format'
import { cn } from '@/lib/utils'

/** The four KPI cards (C8): the total by the shown Scope 3 method, then each scope with its
 * share of that total. */
export function KpiCards({
  period,
  emissionType,
  selection,
  onEmissionType,
}: {
  period: DashboardPeriod
  emissionType: EmissionType
  selection: string
  /** Only the current period's total card carries the switch, and only for an org on both. */
  onEmissionType?: (type: EmissionType) => void
}) {
  const t = useTranslations('dashboard.kpis')
  const format = useDashboardFormat()
  const protocol = emissionType === 'ghg_protocol'
  const total = toNumber(protocol ? period.totalProtocol : period.totalDefra)
  const scope3 = toNumber(protocol ? period.scope3Protocol : period.scope3Defra)
  const scope3Title =
    selection === 'both' ? (protocol ? t('scope3GhgProtocol') : t('scope3Defra')) : t('scope3')
  const scopes = [
    { title: t('scope1'), value: toNumber(period.scope1) },
    { title: t('scope2'), value: toNumber(period.scope2) },
    { title: scope3Title, value: scope3 },
  ]

  return (
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
      <Card size="sm" className="gap-2 px-4">
        <h3 className="text-sm font-medium text-muted-foreground">{t('total')}</h3>
        <Figure value={format.kpi(total)} unit={t('unit')} large />
        {onEmissionType && selection === 'both' && (
          <ToggleGroup
            aria-label={t('method')}
            variant="outline"
            size="sm"
            spacing={0}
            className="mt-1"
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
      {scopes.map((scope) => (
        <Card key={scope.title} size="sm" className="gap-2 px-4">
          <h3 className="text-sm font-medium text-muted-foreground">{scope.title}</h3>
          <Figure value={format.kpi(scope.value)} unit={t('unit')} />
          <div className="mt-auto grid gap-1.5">
            <p className="flex items-baseline justify-between gap-2 text-xs">
              <span className="text-muted-foreground">{t('shareOfTotal')}</span>
              <span className="font-medium tabular-nums">{format.share(scope.value, total)}</span>
            </p>
            <ShareBar ratio={total > 0 ? scope.value / total : 0} />
          </div>
        </Card>
      ))}
    </div>
  )
}

/** The percentage beside it carries the value; the bar only lets the eye compare tiles. */
function ShareBar({ ratio }: { ratio: number }) {
  const width = Math.min(Math.max(ratio, 0), 1) * 100
  return (
    <div aria-hidden className="h-1 overflow-hidden rounded-full bg-muted">
      <div className="h-full rounded-full bg-primary" style={{ width: `${width}%` }} />
    </div>
  )
}

export function Figure({ value, unit, large }: { value: string; unit: string; large?: boolean }) {
  return (
    <p className="flex flex-wrap items-baseline gap-x-1.5">
      <span
        className={cn(
          'font-semibold tracking-[-0.02em]',
          large ? 'text-3xl leading-tight' : 'text-2xl leading-tight',
        )}
      >
        {value}
      </span>
      <span className="text-xs text-muted-foreground">{unit}</span>
    </p>
  )
}

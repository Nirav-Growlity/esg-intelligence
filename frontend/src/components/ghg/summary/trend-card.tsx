import { useMemo, useState } from 'react'
import { useTranslations } from 'use-intl'

import type { ScopeSummary } from '@/api/generated/model'
import { ChartCard } from '@/components/dashboard/chart-card'
import { EChart } from '@/components/charts/echart'
import type { ChartTheme } from '@/components/charts/theme'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { isEmpty, monthlyOption } from '@/lib/dashboard/charts'
import { useDashboardFormat } from '@/lib/dashboard/format'
import { useWindowLabels } from '@/lib/dashboard/labels'
import { AVOIDED, monthlyValues } from '@/lib/ghg/summary'

/** The scope's questions month by month over the period, stacked into its total as areas or bars.
 * The avoided emission stands on its own, as it is in no total. */
export function TrendCard({
  title,
  summary,
  names,
  colors,
  theme,
}: {
  title: string
  summary: ScopeSummary
  names: Record<string, string>
  colors: Record<string, string>
  theme: ChartTheme
}) {
  const t = useTranslations('summary.scope')
  const charts = useTranslations('dashboard.charts')
  const format = useDashboardFormat()
  const labels = useWindowLabels()
  const [kind, setKind] = useState<'area' | 'bar'>('area')
  const [hidden, setHidden] = useState<readonly string[]>([])
  const series = useMemo(
    () =>
      summary.categories.map((category, slot) => ({
        key: category.code,
        slot,
        values: monthlyValues(summary, category.code),
      })),
    [summary],
  )
  const option = useMemo(
    () =>
      monthlyOption({
        kind,
        series: series.filter((s) => !hidden.includes(s.key)),
        names,
        ...labels(summary.window),
        theme,
        format,
        colors,
        legend: false,
        stack: { total: charts('total'), apart: [AVOIDED] },
      }),
    [kind, series, hidden, names, labels, summary.window, theme, format, colors, charts],
  )
  return (
    <ChartCard
      title={title}
      folded={isEmpty(series)}
      actions={
        <ToggleGroup
          aria-label={t('chartType')}
          variant="outline"
          size="sm"
          spacing={0}
          value={[kind]}
          onValueChange={(next) => {
            if (next[0] === 'area' || next[0] === 'bar') setKind(next[0])
          }}
        >
          <ToggleGroupItem value="area" className="px-3">
            {t('area')}
          </ToggleGroupItem>
          <ToggleGroupItem value="bar" className="px-3">
            {t('bar')}
          </ToggleGroupItem>
        </ToggleGroup>
      }
      current={
        <div className="grid grid-cols-1 gap-1">
          {/* Not the chart's own: that one runs over the plot where the names need two rows. */}
          <ul className="-mx-1.5 flex flex-wrap gap-x-1">
            {series.map(({ key }) => {
              const shown = !hidden.includes(key)
              return (
                <li key={key}>
                  <button
                    type="button"
                    aria-pressed={shown}
                    onClick={() =>
                      setHidden(shown ? [...hidden, key] : hidden.filter((other) => other !== key))
                    }
                    className="flex min-h-7 items-center gap-1.5 rounded-md px-1.5 text-left text-xs text-muted-foreground transition-[color,opacity] outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50 aria-[pressed=false]:line-through aria-[pressed=false]:opacity-60"
                  >
                    <span
                      aria-hidden
                      className="size-2.5 shrink-0 rounded-xs"
                      style={{ backgroundColor: colors[key] }}
                    />
                    {names[key]}
                  </button>
                </li>
              )
            })}
          </ul>
          <EChart option={option} label={charts('monthly', { title })} className="h-72" />
        </div>
      }
    />
  )
}

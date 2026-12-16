import type { ReactNode } from 'react'
import { useTranslations } from 'use-intl'

import { SimpleSelect } from '@/components/simple-select'
import { Card, CardAction, CardContent, CardHeader, CardTitle } from '@/components/ui/card'

/** A chart card: title, its own controls, and the current chart beside the baseline one. */
export function ChartCard({
  title,
  actions,
  current,
  baseline,
  baselineTitle,
}: {
  title: string
  actions?: ReactNode
  current: ReactNode
  baseline?: ReactNode
  baselineTitle?: string
}) {
  const t = useTranslations('dashboard.periods')
  return (
    <Card className="min-w-0">
      <CardHeader className="items-center">
        <CardTitle>
          <h2>{title}</h2>
        </CardTitle>
        {actions && <CardAction className="flex flex-wrap gap-2">{actions}</CardAction>}
      </CardHeader>
      <CardContent>
        {baseline ? (
          <div className="grid gap-6 md:grid-cols-2">
            <section className="grid min-w-0 content-start gap-2">
              <h3 className="text-xs font-medium text-muted-foreground">{t('current')}</h3>
              {current}
            </section>
            <section className="grid min-w-0 content-start gap-2">
              <h3 className="text-xs font-medium text-muted-foreground">{baselineTitle}</h3>
              {baseline}
            </section>
          </div>
        ) : (
          current
        )}
      </CardContent>
    </Card>
  )
}

/** The per-chart calendar year (C6); hidden when the window is one calendar year. */
export function ChartYear({
  years,
  value,
  onChange,
}: {
  years: number[]
  value: number
  onChange: (year: number) => void
}) {
  const t = useTranslations('dashboard.charts')
  if (years.length <= 1) return null
  return (
    <SimpleSelect
      aria-label={t('year')}
      className="w-24"
      value={String(value)}
      options={years.map((y) => ({ value: String(y), label: String(y) }))}
      onChange={(y) => onChange(Number(y))}
    />
  )
}

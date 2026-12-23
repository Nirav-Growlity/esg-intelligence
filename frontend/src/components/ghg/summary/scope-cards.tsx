import type { ReactNode } from 'react'
import { useLocale, useTranslations } from 'use-intl'

import type { ScopeSummary } from '@/api/generated/model'
import { Change, Figure, Sparkline } from '@/components/dashboard/kpi-cards'
import { Card } from '@/components/ui/card'
import { Progress } from '@/components/ui/progress'
import type { YearType } from '@/lib/dashboard/filters'
import { toNumber } from '@/lib/dashboard/format'
import { usePeriodLabel } from '@/lib/dashboard/labels'
import {
  categoryShare,
  completion,
  monthlyValues,
  previousRatio,
  summaryAmount,
} from '@/lib/ghg/summary'
import { useTweenedNumber } from '@/lib/use-tweened-number'

/** Four figure cards by the room they have, not the window's: the question list can stand beside
 * them. */
export function CardGrid({ children }: { children: ReactNode }) {
  return (
    <div className="@container">
      <div className="grid gap-3 @md:grid-cols-2 @4xl:grid-cols-4">{children}</div>
    </div>
  )
}

export function FigureCard({ title, children }: { title: string; children: ReactNode }) {
  return (
    <Card size="sm" className="gap-2 px-4">
      <h2 className="text-sm font-medium text-muted-foreground">{title}</h2>
      {children}
    </Card>
  )
}

function Amount({ value }: { value: number }) {
  const locale = useLocale()
  const unit = useTranslations('dashboard.kpis')('unit')
  return <Figure value={summaryAmount(useTweenedNumber(value), locale)} unit={unit} />
}

/** The scope's total: its change against the period before, where there is one, and its months. */
export function TotalCard({
  title,
  summary,
  yearType,
  color,
}: {
  title: string
  summary: ScopeSummary
  yearType: YearType
  color: string
}) {
  const charts = useTranslations('dashboard.charts')
  const periodLabel = usePeriodLabel()
  const total = toNumber(summary.total)
  const { previous } = summary
  return (
    <FigureCard title={title}>
      <Amount value={total} />
      {previous && (
        <Change
          change={{
            ratio: previousRatio(total, toNumber(previous.total)),
            period: periodLabel(previous.window, yearType),
          }}
        />
      )}
      <div className="mt-auto">
        <Sparkline
          values={monthlyValues(summary)}
          color={color}
          label={charts('trend', { title })}
        />
      </div>
    </FigureCard>
  )
}

/** The largest category with its share of the scope. */
export function HighestCard({
  title,
  scopeName,
  top,
  total,
}: {
  title: string
  scopeName: string
  top: { name: string; value: number } | undefined
  total: number
}) {
  const t = useTranslations('summary.scope')
  const locale = useLocale()
  return (
    <FigureCard title={title}>
      {top ? (
        <>
          <Amount value={top.value} />
          <p className="text-sm">{top.name}</p>
          <p className="text-xs text-muted-foreground tabular-nums">
            {t('ofScope', { share: categoryShare(top.value, total, locale), scope: scopeName })}
          </p>
        </>
      ) : (
        <p className="text-sm text-muted-foreground">{t('none')}</p>
      )}
    </FigureCard>
  )
}

export function ActiveCard({ active, all }: { active: number; all: number }) {
  const t = useTranslations('summary.scope')
  return (
    <FigureCard title={t('activeCategories')}>
      <Figure value={String(active)} unit={`/ ${all}`} />
    </FigureCard>
  )
}

/** The questions answered in the period, of the scope's questions. */
export function CompletionCard({ progress }: { progress: ScopeSummary['progress'] }) {
  const t = useTranslations('summary.scope')
  const tg = useTranslations('ghg.page')
  const locale = useLocale()
  const done = completion(progress)
  const shown = new Intl.NumberFormat(locale, { style: 'percent' }).format(done / 100)
  return (
    <FigureCard title={t('dataCompletion')}>
      <Figure
        value={shown}
        unit={tg('progress', { answered: progress.answered, total: progress.total })}
      />
      <Progress
        value={done}
        aria-label={t('dataCompletion')}
        className={
          done === 100 ? 'mt-auto **:data-[slot=progress-indicator]:bg-success' : 'mt-auto'
        }
      />
    </FigureCard>
  )
}

import { useFormatter, useTranslations } from 'use-intl'

import type { SiteListRow } from '@/api/generated/model'
import { Labelled, MonthYear } from '@/components/dashboard/filters-bar'
import { PeriodKinds, PeriodPanel } from '@/components/period-panel'
import { MultiSearchSelect } from '@/components/search-select'
import { calendarNow } from '@/lib/period'
import {
  type MeasurementYear,
  monthEnd,
  monthStart,
  toYearMonth,
  type YearMonth,
} from '@/lib/reports/ghg'

// The pickers offer ten years back and the next year, so a financial year running into it fits.
const YEARS_BACK = 9

/** Sites (none is all sites), measurement year and the From/To months (TableData.tsx:470-520). */
export function GhgReportFilters({
  sites,
  siteIds,
  measurementYear,
  start,
  end,
  onSites,
  onMeasurementYear,
  onPeriod,
}: {
  sites: SiteListRow[]
  siteIds: string[]
  measurementYear: MeasurementYear
  start: string
  end: string
  onSites: (ids: string[]) => void
  onMeasurementYear: (myear: MeasurementYear) => void
  onPeriod: (period: { start: string; end: string }) => void
}) {
  const t = useTranslations('reports.ghg')
  const format = useFormatter()
  const now = calendarNow()
  const from = toYearMonth(start)
  const to = toYearMonth(end)
  const floor: YearMonth = { year: now.year - YEARS_BACK, month: 1 }
  const ceiling: YearMonth = { year: now.year + 1, month: 12 }
  const month = (v: YearMonth) => new Date(Date.UTC(v.year, v.month - 1, 15))

  return (
    <div className="flex flex-wrap items-end gap-x-3 gap-y-3">
      <Labelled label={t('sites')}>
        <div className="w-full min-w-56 sm:w-72">
          <MultiSearchSelect
            aria-label={t('sites')}
            value={siteIds}
            onChange={onSites}
            options={sites.map((site) => ({ value: site.id, label: site.name }))}
            placeholder={t('allSites')}
            emptyText={t('noSites')}
          />
        </div>
      </Labelled>
      <PeriodPanel
        label={t('measurementYear')}
        value={format.dateTimeRange(month(from), month(to), {
          month: 'short',
          year: 'numeric',
          timeZone: 'UTC',
        })}
        note={t(measurementYear)}
      >
        <PeriodKinds
          label={t('measurementYear')}
          value={measurementYear}
          kinds={[
            { value: 'cy', label: t('cy') },
            { value: 'fy', label: t('fy') },
          ]}
          onChange={onMeasurementYear}
        />
        <Labelled label={t('from')}>
          <MonthYear
            label={t('from')}
            value={from}
            min={floor}
            max={to}
            onChange={(next) => onPeriod({ start: monthStart(next), end })}
          />
        </Labelled>
        <Labelled label={t('to')}>
          <MonthYear
            label={t('to')}
            value={to}
            min={from}
            max={ceiling}
            onChange={(next) => onPeriod({ start, end: monthEnd(next) })}
          />
        </Labelled>
      </PeriodPanel>
    </div>
  )
}

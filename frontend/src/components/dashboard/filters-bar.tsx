import { ArrowLeftRight, MapPin } from 'lucide-react'
import type { ReactNode } from 'react'
import { useFormatter, useTranslations } from 'use-intl'

import type { DashboardSite } from '@/api/generated/model'
import { PeriodGrid, PeriodKinds, PeriodPanel } from '@/components/period-panel'
import { SimpleSelect } from '@/components/simple-select'
import { Switch } from '@/components/ui/switch'
import {
  baselineOptions,
  clampYearMonth,
  type Filters,
  fyLabel,
  monthsBetween,
  periodFor,
  switchYearType,
  timeframeBounds,
  type YearMonth,
  yearOptions,
  yearsBetween,
  type YearType,
} from '@/lib/dashboard/filters'
import { usePeriodLabel } from '@/lib/dashboard/labels'
import { ALL_SITES } from '@/lib/dashboard/sites'

import { ExportPdfButton } from './export-pdf-button'

const TYPES: { value: YearType; key: 'cy' | 'fy' | 'timeframe' }[] = [
  { value: 'CY', key: 'cy' },
  { value: 'FY', key: 'fy' },
  { value: 'TIMEFRAME', key: 'timeframe' },
]

/** The filters (S1) beside the title: location, then the period (ADR 0034). */
export function FiltersBar({
  filters,
  site,
  sites,
  allSites,
  onFilters,
  onSite,
}: {
  filters: Filters
  site: string
  sites: DashboardSite[]
  allSites: boolean
  onFilters: (next: Filters) => void
  onSite: (site: string) => void
}) {
  const t = useTranslations('dashboard.filters')
  const siteOptions = [
    ...(allSites ? [{ value: ALL_SITES, label: t('allSite') }] : []),
    ...sites.map((s) => ({ value: s.id, label: s.name })),
  ]

  return (
    <>
      <SimpleSelect
        raised
        aria-label={t('locations')}
        className="w-auto max-w-56"
        icon={<MapPin className="text-muted-foreground" />}
        value={site}
        options={siteOptions}
        onChange={onSite}
      />
      <PeriodFilter filters={filters} onFilters={onFilters} comparable />
      <ExportPdfButton filters={filters} site={site} />
    </>
  )
}

/** The period button and its panel: CY, FY or Timeframe, the year or From and To, and the
 * baseline where the screen compares (ADR 0034). */
export function PeriodFilter({
  filters,
  onFilters,
  comparable,
}: {
  filters: Filters
  onFilters: (next: Filters) => void
  comparable?: boolean
}) {
  const t = useTranslations('dashboard.filters')
  const tk = useTranslations('dashboard.kpis')
  const periodLabel = usePeriodLabel()
  const { yearType, baselineYear } = filters
  const bounds = timeframeBounds(filters)
  return (
    <PeriodPanel
      label={t('reportingYear')}
      value={periodLabel(filters, yearType)}
      note={
        yearType !== 'TIMEFRAME' && baselineYear !== null
          ? tk('versus', { period: yearLabel(baselineYear, yearType) })
          : undefined
      }
    >
      <PeriodKinds
        label={t('reportingYear')}
        value={yearType}
        kinds={TYPES.map((type) => ({ value: type.value, label: t(type.key) }))}
        onChange={(type) => onFilters(switchYearType(filters, type))}
      />
      {yearType === 'TIMEFRAME' ? (
        <div className="grid gap-3">
          <Labelled label={t('from')}>
            <MonthYear
              label={t('from')}
              value={{ year: filters.fromYear, month: filters.fromMonth }}
              min={bounds.from.min}
              max={bounds.from.max}
              onChange={(v) => onFilters({ ...filters, fromYear: v.year, fromMonth: v.month })}
            />
          </Labelled>
          <Labelled label={t('to')}>
            <MonthYear
              label={t('to')}
              value={{ year: filters.toYear, month: filters.toMonth }}
              min={bounds.to.min}
              max={bounds.to.max}
              onChange={(v) => onFilters({ ...filters, toYear: v.year, toMonth: v.month })}
            />
          </Labelled>
        </div>
      ) : (
        <>
          <PeriodGrid
            label={t('year')}
            columns={5}
            value={String(filters.fromYear)}
            options={withValue(yearOptions(yearType), filters.fromYear, yearType)}
            onPick={(year) => onFilters({ ...filters, ...periodFor(yearType, Number(year)) })}
          />
          {comparable && (
            <>
              <label className="-mx-3 flex min-h-8 items-center gap-2 border-t px-3 pt-3">
                <ArrowLeftRight className="size-4 text-muted-foreground" aria-hidden />
                <span className="flex-1 font-medium">{t('baseline')}</span>
                <Switch
                  checked={baselineYear !== null}
                  onCheckedChange={(on) =>
                    onFilters({ ...filters, baselineYear: on ? filters.fromYear - 1 : null })
                  }
                />
              </label>
              {baselineYear !== null && (
                <PeriodGrid
                  label={t('baseline')}
                  columns={5}
                  outlined
                  value={String(baselineYear)}
                  options={withValue(baselineOptions(yearType), baselineYear, yearType)}
                  onPick={(year) => onFilters({ ...filters, baselineYear: Number(year) })}
                />
              )}
            </>
          )}
        </>
      )}
    </PeriodPanel>
  )
}

const yearLabel = (year: number, yearType: YearType) =>
  yearType === 'FY' ? fyLabel(year) : String(year)

/** Oldest first; an older year from a shared link stays selectable instead of showing blank. */
function withValue(
  options: { value: string; label: string }[],
  year: number,
  yearType: 'CY' | 'FY',
) {
  const known = options.some((o) => o.value === String(year))
  const all = known
    ? options
    : [...options, { value: String(year), label: yearLabel(year, yearType) }]
  return all.toSorted((a, b) => Number(a.value) - Number(b.value))
}

export function Labelled({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="grid gap-1.5">
      <span aria-hidden className="text-xs font-medium text-muted-foreground">
        {label}
      </span>
      {children}
    </div>
  )
}

export function MonthYear({
  label,
  value,
  min,
  max,
  onChange,
}: {
  label: string
  value: YearMonth
  min: YearMonth
  max: YearMonth
  onChange: (next: YearMonth) => void
}) {
  const t = useTranslations('dashboard.filters')
  const format = useFormatter()
  const months = monthsBetween(value.year, min, max)
  if (!months.includes(value.month)) months.push(value.month)
  months.sort((a, b) => a - b)
  return (
    <div className="flex gap-1.5" role="group" aria-label={label}>
      <SimpleSelect
        raised
        aria-label={`${label} ${t('month')}`}
        className="w-32"
        value={String(value.month)}
        options={months.map((m) => ({
          value: String(m),
          label: format.dateTime(new Date(Date.UTC(2000, m - 1, 15)), {
            month: 'long',
            timeZone: 'UTC',
          }),
        }))}
        onChange={(m) => onChange({ year: value.year, month: Number(m) })}
      />
      <SimpleSelect
        raised
        aria-label={`${label} ${t('year')}`}
        className="w-24"
        value={String(value.year)}
        options={yearsBetween(min, max, value).map((y) => ({ value: String(y), label: String(y) }))}
        onChange={(y) =>
          onChange(clampYearMonth({ year: Number(y), month: value.month }, min, max))
        }
      />
    </div>
  )
}

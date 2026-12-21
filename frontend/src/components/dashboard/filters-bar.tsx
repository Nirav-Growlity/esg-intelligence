import type { ReactNode } from 'react'
import { useFormatter, useTranslations } from 'use-intl'

import type { DashboardSite } from '@/api/generated/model'
import { SimpleSelect } from '@/components/simple-select'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import {
  baselineOptions,
  clampYearMonth,
  type Filters,
  monthsBetween,
  periodFor,
  switchYearType,
  timeframeBounds,
  type YearMonth,
  yearOptions,
  yearsBetween,
  type YearType,
} from '@/lib/dashboard/filters'
import { ALL_SITES } from '@/lib/dashboard/sites'

import { ExportPdfButton } from './export-pdf-button'

const TYPES: { value: YearType; key: 'cy' | 'fy' | 'timeframe' }[] = [
  { value: 'CY', key: 'cy' },
  { value: 'FY', key: 'fy' },
  { value: 'TIMEFRAME', key: 'timeframe' },
]

const NO_BASELINE = 'none'

/** The filter row (S1): reporting year type, year or From/To, location, baseline. */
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
  const timeframe = filters.yearType === 'TIMEFRAME'
  const bounds = timeframeBounds(filters)
  const siteOptions = [
    ...(allSites ? [{ value: ALL_SITES, label: t('allSite') }] : []),
    ...sites.map((s) => ({ value: s.id, label: s.name })),
  ]

  return (
    <div className="flex flex-wrap items-end gap-x-3 gap-y-3">
      <Labelled label={t('reportingYear')}>
        <ToggleGroup
          aria-label={t('reportingYear')}
          variant="outline"
          spacing={0}
          value={[filters.yearType]}
          onValueChange={(next) => {
            const picked = TYPES.find((type) => type.value === next[0])
            if (picked) onFilters(switchYearType(filters, picked.value))
          }}
        >
          {TYPES.map((type) => (
            <ToggleGroupItem key={type.value} value={type.value} className="px-3">
              {t(type.key)}
            </ToggleGroupItem>
          ))}
        </ToggleGroup>
      </Labelled>

      {filters.yearType === 'TIMEFRAME' ? (
        <>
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
        </>
      ) : (
        <Labelled label={t('year')}>
          <SimpleSelect
            aria-label={t('year')}
            className="w-28"
            value={String(filters.fromYear)}
            options={withValue(yearOptions(filters.yearType), filters.fromYear, filters.yearType)}
            onChange={(year) => {
              const type = filters.yearType === 'FY' ? 'FY' : 'CY'
              onFilters({ ...filters, ...periodFor(type, Number(year)) })
            }}
          />
        </Labelled>
      )}

      <Labelled label={t('locations')}>
        <SimpleSelect
          aria-label={t('locations')}
          className="w-52"
          value={site}
          options={siteOptions}
          onChange={onSite}
        />
      </Labelled>

      {!timeframe && (
        <Labelled label={t('baseline')}>
          <SimpleSelect
            aria-label={t('baseline')}
            className="w-36"
            value={filters.baselineYear === null ? NO_BASELINE : String(filters.baselineYear)}
            options={[
              { value: NO_BASELINE, label: t('noComparison') },
              ...withValue(
                baselineOptions(filters.yearType),
                filters.baselineYear,
                filters.yearType,
              ),
            ]}
            onChange={(value) =>
              onFilters({ ...filters, baselineYear: value === NO_BASELINE ? null : Number(value) })
            }
          />
        </Labelled>
      )}

      <div className="ml-auto">
        <ExportPdfButton filters={filters} site={site} />
      </div>
    </div>
  )
}

/** An older year from a shared link stays selectable instead of showing blank. */
function withValue(
  options: { value: string; label: string }[],
  year: number | null,
  yearType: YearType,
) {
  if (year === null || options.some((o) => o.value === String(year))) return options
  const label = yearType === 'FY' ? `${year}-${String(year + 1).slice(-2)}` : String(year)
  return [...options, { value: String(year), label }]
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

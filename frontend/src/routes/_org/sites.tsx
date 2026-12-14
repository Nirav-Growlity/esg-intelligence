import { createFileRoute, redirect, useNavigate } from '@tanstack/react-router'
import { useFormatter, useTranslations } from 'use-intl'

import { useSitesList } from '@/api/generated/sites/sites'
import { PageHeader } from '@/components/page-header'
import { SimpleSelect } from '@/components/simple-select'
import { SiteSearch, SiteTable } from '@/components/sites/site-table'
import { useFormatDate } from '@/lib/format'
import { calendarNow, parsePeriodSearch, sitesPeriod } from '@/lib/period'
import { useSession } from '@/lib/session'
import { useSiteSearch } from '@/lib/sites'

// The year picker offers this year and the ten before it.
const YEARS_BACK = 10

/** The sites the user reaches, for the chosen month (sites.md, `/sites`). The scope
 * completion and emission columns arrive with entries (M4). */
export const Route = createFileRoute('/_org/sites')({
  validateSearch: parsePeriodSearch,
  beforeLoad: ({ search }) => {
    const period = sitesPeriod(search)
    if (period.redirect) {
      throw redirect({ to: '/sites', search: { month: period.month, year: period.year } })
    }
  },
  component: SitesPage,
})

function SitesPage() {
  const t = useTranslations('sites')
  const session = useSession()
  const formatDate = useFormatDate()
  const navigate = useNavigate({ from: Route.fullPath })
  const period = sitesPeriod(Route.useSearch())
  const list = useSitesList()
  const search = useSiteSearch(list.data?.items)

  return (
    <>
      <PageHeader
        title={t('title')}
        actions={
          <>
            {search.searchable && <SiteSearch value={search.query} onChange={search.setQuery} />}
            <PeriodPicker
              month={period.month}
              year={period.year}
              onChange={(next) => void navigate({ search: next })}
            />
          </>
        }
      />
      <SiteTable
        rows={search.rows}
        loading={list.isPending}
        error={list.isError}
        emptyText={t('empty')}
        extraColumn={{
          header: t('columns.expiryDate'),
          cell: () => (
            <span className="whitespace-nowrap tabular-nums">
              {formatDate(session.org?.expiryDate)}
            </span>
          ),
        }}
      />
    </>
  )
}

/** Month and year; later months of this year are left out, as the server-side rule refuses them. */
function PeriodPicker({
  month,
  year,
  onChange,
}: {
  month: string
  year: string
  onChange: (next: { month: string; year: string }) => void
}) {
  const t = useTranslations('sites.period')
  const format = useFormatter()
  const now = calendarNow()
  const isCurrentYear = Number(year) === now.year
  const months = Array.from({ length: isCurrentYear ? now.month : 12 }, (_, i) => ({
    value: String(i + 1),
    label: format.dateTime(new Date(Date.UTC(2000, i, 15)), { month: 'long' }),
  }))
  const years = Array.from({ length: YEARS_BACK + 1 }, (_, i) => {
    const value = String(now.year - i)
    return { value, label: value }
  })
  // A financial-year link ("2025-26") keeps working; it shows as its own option.
  if (!years.some((y) => y.value === year)) years.unshift({ value: year, label: year })

  return (
    <div className="flex gap-2">
      <SimpleSelect
        aria-label={t('month')}
        value={month}
        options={months}
        onChange={(next) => onChange({ month: next, year })}
        className="w-36"
      />
      <SimpleSelect
        aria-label={t('year')}
        value={year}
        options={years}
        onChange={(next) => {
          const latest = Number(next) === now.year ? now.month : 12
          onChange({ month: String(Math.min(Number(month), latest)), year: next })
        }}
        className="w-28"
      />
    </div>
  )
}

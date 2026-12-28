import { Download } from 'lucide-react'
import { type SubmitEvent, useState } from 'react'
import { toast } from 'sonner'
import { useFormatter, useTranslations } from 'use-intl'

import {
  dashboardStaffLoginsAll,
  useDashboardStaff,
  useDashboardStaffLogins,
} from '@/api/generated/dashboard/dashboard'
import type { LoginRow, StaffDashboard as Landing } from '@/api/generated/model'
import { EndingPlans, WaitingRequests } from '@/components/admin/dashboard-attention'
import { PageSection } from '@/components/admin/page-section'
import { Figure } from '@/components/dashboard/kpi-cards'
import { PageHeader } from '@/components/page-header'
import { Pager } from '@/components/pager'
import { SimpleSelect } from '@/components/simple-select'
import { TableMessage, TableSkeleton } from '@/components/table-states'
import { Button } from '@/components/ui/button'
import { Field, FieldError, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { SUPER_ADMIN } from '@/lib/access'
import { toNumber, useDashboardFormat } from '@/lib/dashboard/format'
import { useFormatDate } from '@/lib/format'
import { useSession } from '@/lib/session'
import {
  type Cell,
  downloadSheet,
  ipShown,
  PAGE_SIZES,
  type StaffSearch,
  userShown,
} from '@/lib/staff-dashboard'
import { cn } from '@/lib/utils'

type Method = 'defra' | 'ghg_protocol'

/** The staff landing (navigation.md, Screens): the totals, what needs someone, the newest records
 * and login history. */
export function StaffDashboard({
  search,
  onSearch,
}: {
  search: StaffSearch
  onSearch: (next: StaffSearch) => void
}) {
  const t = useTranslations('admin.dashboard')
  const landing = useDashboardStaff()
  const { staff } = useSession()
  const decides = staff?.role === SUPER_ADMIN
  const seesOrgs = staff?.grants.includes('organizations.view') ?? false
  return (
    <>
      <PageHeader title={t('title')} />
      <div className="grid gap-8 [&>*]:min-w-0">
        <Totals landing={landing.data} failed={landing.isError} />
        {(decides || seesOrgs) && (
          <div className={cn('grid gap-8', decides && seesOrgs && 'xl:grid-cols-2')}>
            {decides && <WaitingRequests />}
            {seesOrgs && <EndingPlans />}
          </div>
        )}
        <LatestAdditions
          landing={landing.data}
          loading={landing.isPending}
          failed={landing.isError}
        />
        <LoginActivity search={search} onSearch={onSearch} />
      </div>
    </>
  )
}

function Totals({ landing, failed }: { landing?: Landing; failed: boolean }) {
  const t = useTranslations('admin.dashboard.cards')
  const format = useFormatter()
  const amounts = useDashboardFormat()
  const [method, setMethod] = useState<Method>('defra')
  // DashboardCard.tsx:36: a value that didn't arrive shows a dash.
  const missing = failed ? '—' : undefined
  const count = (value?: number) => (landing ? format.number(value ?? 0) : missing)
  const ghg = landing
    ? amounts.chart(toNumber(method === 'defra' ? landing.ghgDefra : landing.ghgProtocol))
    : missing
  return (
    <div className="flex flex-wrap items-center gap-x-8 gap-y-4 border-y py-4">
      <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-6 gap-y-4 max-sm:w-full sm:flex sm:flex-wrap sm:gap-8 sm:*:not-first:border-l sm:*:not-first:pl-8">
        <Total title={t('organizations')} value={count(landing?.organizations)} />
        <Total title={t('sites')} value={count(landing?.sites)} />
        <Total title={t('users')} value={count(landing?.users)} />
        <Total title={t('ghg')} value={ghg} unit={t('unit')} />
      </dl>
      <ToggleGroup
        aria-label={t('method')}
        spacing={0}
        value={[method]}
        onValueChange={([picked]) => {
          if (picked === 'defra' || picked === 'ghg_protocol') setMethod(picked)
        }}
      >
        <ToggleGroupItem value="defra">{t('defra')}</ToggleGroupItem>
        <ToggleGroupItem value="ghg_protocol">{t('ghgProtocol')}</ToggleGroupItem>
      </ToggleGroup>
    </div>
  )
}

function Total({ title, value, unit = '' }: { title: string; value?: string; unit?: string }) {
  return (
    <div className="grid content-start gap-0.5">
      <dt className="text-sm text-muted-foreground">{title}</dt>
      <dd>
        {value === undefined ? (
          <Skeleton className="my-1 h-6 w-20" />
        ) : (
          <Figure value={value} unit={unit} />
        )}
      </dd>
    </div>
  )
}

function ExcelButton({
  onClick,
  disabled,
  pending = false,
}: {
  onClick: () => void
  disabled?: boolean
  pending?: boolean
}) {
  const t = useTranslations('admin.dashboard')
  return (
    <Button variant="outline" size="sm" onClick={onClick} disabled={disabled} pending={pending}>
      {!pending && <Download data-icon="inline-start" />}
      {t('excel')}
    </Button>
  )
}

// Longer cells wrap, at a width that keeps the row low; shorter ones stay whole.
const ONE_LINE = 44

/** One table of text, in its own frame. */
function CellTable({
  headers,
  rows,
  loading,
  failed,
  skeletonRows,
}: {
  headers: string[]
  rows: { id: string; cells: Cell[] }[]
  loading: boolean
  failed: boolean
  skeletonRows: number
}) {
  const tc = useTranslations('app.common')
  return (
    <div className="overflow-x-auto rounded-xl border bg-card">
      <Table>
        <TableHeader>
          <TableRow className="bg-muted/50 hover:bg-muted/50">
            {headers.map((header) => (
              <TableHead key={header} className="first:pl-4 last:pr-4">
                {header}
              </TableHead>
            ))}
          </TableRow>
        </TableHeader>
        <TableBody>
          {loading ? (
            <TableSkeleton columns={headers.length} rows={skeletonRows} />
          ) : failed ? (
            <TableMessage columns={headers.length}>{tc('loadFailed')}</TableMessage>
          ) : rows.length === 0 ? (
            <TableMessage columns={headers.length}>{tc('noRecord')}</TableMessage>
          ) : (
            rows.map((row) => (
              <TableRow key={row.id}>
                {row.cells.map((cell, column) => (
                  <TableCell
                    key={column}
                    className={cn(
                      'first:pl-4 first:text-muted-foreground last:pr-4 nth-2:font-medium',
                      cell.length > ONE_LINE &&
                        'max-w-md min-w-72 [overflow-wrap:anywhere] whitespace-normal',
                    )}
                  >
                    {cell}
                  </TableCell>
                ))}
              </TableRow>
            ))
          )}
        </TableBody>
      </Table>
    </div>
  )
}

const LATEST = ['organizations', 'sites', 'users'] as const

/** Dashboard.tsx:229-286: the newest records of one kind at a time; each file holds the rows on
 * screen. */
function LatestAdditions({
  landing,
  loading,
  failed,
}: {
  landing?: Landing
  loading: boolean
  failed: boolean
}) {
  const t = useTranslations('admin.dashboard')
  const tc = useTranslations('app.common')
  const date = useFormatDate()
  const [shown, setShown] = useState<(typeof LATEST)[number]>('organizations')
  const c = (key: string) => t(`columns.${key}`)
  const tables = {
    organizations: {
      headers: [
        c('date'),
        c('organization'),
        c('description'),
        c('measurementYear'),
        c('expiryDate'),
      ],
      rows: (landing?.recentOrganizations ?? []).map((o) => ({
        id: o.id,
        cells: [date(o.createdAt), o.companyName, o.about, o.measurementYear, date(o.expiryDate)],
      })),
      skeletonRows: 5,
      sheet: 'Organizations',
    },
    sites: {
      headers: [c('date'), c('organization'), c('site'), c('measurementYear'), c('expiryDate')],
      rows: (landing?.recentSites ?? []).map((s) => ({
        id: s.id,
        cells: [
          date(s.createdAt),
          s.companyName ?? '',
          s.name,
          s.measurementYear ?? '',
          date(s.expiryDate),
        ],
      })),
      skeletonRows: 10,
      sheet: 'Sites',
    },
    users: {
      headers: [c('date'), c('organization'), c('name'), c('email'), c('active')],
      rows: (landing?.recentUsers ?? []).map((u) => ({
        id: u.id,
        cells: [
          date(u.createdAt),
          u.companyName ?? '',
          u.name,
          u.email,
          u.isActive ? t('activeTrue') : t('activeFalse'),
        ],
      })),
      skeletonRows: 10,
      sheet: 'Users',
    },
  }
  const { headers, rows, skeletonRows, sheet } = tables[shown]
  return (
    <PageSection
      title={t('latest')}
      actions={
        <>
          <ToggleGroup
            aria-label={t('latest')}
            spacing={0}
            value={[shown]}
            onValueChange={([picked]) => {
              const next = LATEST.find((kind) => kind === picked)
              if (next) setShown(next)
            }}
          >
            {LATEST.map((kind) => (
              <ToggleGroupItem key={kind} value={kind}>
                {t(`tabs.${kind}`)}
              </ToggleGroupItem>
            ))}
          </ToggleGroup>
          <ExcelButton
            disabled={loading || failed}
            onClick={() =>
              void downloadSheet(
                `latest-${shown}-additions`,
                sheet,
                headers,
                rows.map(({ cells }) => cells),
              ).catch(() => toast.error(tc('somethingWrong')))
            }
          />
        </>
      }
    >
      <CellTable
        headers={headers}
        rows={rows}
        loading={loading}
        failed={failed}
        skeletonRows={skeletonRows}
      />
    </PageSection>
  )
}

function useLoginCells() {
  const t = useTranslations('admin.dashboard')
  const date = useFormatDate()
  const words = {
    unknownUser: t('unknownUser'),
    deleted: (name: string) => t('deletedUser', { name }),
  }
  return (row: LoginRow): Cell[] => [
    date(row.createdAt),
    userShown(row, words),
    row.email || t('unknownEmail'),
    ipShown(row.ipAddress, t('notDetected')),
    row.browser,
  ]
}

function LoginActivity({
  search,
  onSearch,
}: {
  search: StaffSearch
  onSearch: (next: StaffSearch) => void
}) {
  const t = useTranslations('admin.dashboard')
  const cells = useLoginCells()
  const [exporting, setExporting] = useState(false)
  const range = { from: search.from, to: search.to }
  const logins = useDashboardStaffLogins({ ...range, page: search.page, pageSize: search.pageSize })
  const c = (key: string) => t(`columns.${key}`)
  const headers = [c('date'), c('userName'), c('email'), c('ipAddress'), c('browser')]
  const data = logins.data

  async function exportAll() {
    setExporting(true)
    try {
      const all = await dashboardStaffLoginsAll(range)
      await downloadSheet('recent-login-activity', 'Login Activity', headers, all.items.map(cells))
    } catch {
      toast.error(t('exportFailed'))
    } finally {
      setExporting(false)
    }
  }

  return (
    <PageSection
      title={t('sections.logins')}
      actions={<ExcelButton onClick={() => void exportAll()} pending={exporting} />}
    >
      <div className="grid gap-3">
        <DateFilter key={`${range.from}|${range.to}`} search={search} onSearch={onSearch} />
        <CellTable
          headers={headers}
          rows={(data?.items ?? []).map((row) => ({ id: row.id, cells: cells(row) }))}
          loading={logins.isPending}
          failed={logins.isError}
          skeletonRows={search.pageSize}
        />
        {data && data.total > 0 && (
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2 text-sm text-muted-foreground">
              <span>{t('pageSize')}</span>
              <SimpleSelect
                aria-label={t('pageSize')}
                className="w-20"
                value={String(search.pageSize)}
                onChange={(value) => onSearch({ ...search, page: 1, pageSize: Number(value) })}
                options={sizesWith(search.pageSize).map((size) => ({
                  value: String(size),
                  label: String(size),
                }))}
              />
              <span className="tabular-nums">{t('totalRecords', { count: data.total })}</span>
            </div>
            <Pager
              page={data.page}
              pages={data.totalPages}
              onPage={(page) => onSearch({ ...search, page })}
            />
          </div>
        )}
      </div>
    </PageSection>
  )
}

/** Dashboard.tsx:150-177: Apply checks the order before it navigates; Reset goes back to the
 * current month and 10 rows. */
function DateFilter({
  search,
  onSearch,
}: {
  search: StaffSearch
  onSearch: (next: StaffSearch) => void
}) {
  const t = useTranslations('admin.dashboard')
  const [from, setFrom] = useState(search.from ?? '')
  const [to, setTo] = useState(search.to ?? '')
  const [reversed, setReversed] = useState(false)

  function apply(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    if (from && to && from > to) {
      setReversed(true)
      return
    }
    setReversed(false)
    onSearch({
      page: 1,
      pageSize: search.pageSize,
      ...(from && { from }),
      ...(to && { to }),
    })
  }

  return (
    <form onSubmit={apply} className="grid gap-2">
      <div className="flex flex-wrap items-end gap-2">
        <Field className="w-40 gap-1">
          <FieldLabel htmlFor="login-from">{t('from')}</FieldLabel>
          <Input
            id="login-from"
            type="date"
            value={from}
            onChange={(e) => setFrom(e.target.value)}
          />
        </Field>
        <Field className="w-40 gap-1">
          <FieldLabel htmlFor="login-to">{t('to')}</FieldLabel>
          <Input id="login-to" type="date" value={to} onChange={(e) => setTo(e.target.value)} />
        </Field>
        <Button type="submit" variant="outline">
          {t('apply')}
        </Button>
        <Button
          type="button"
          variant="ghost"
          disabled={!from && !to}
          onClick={() => onSearch({ page: 1, pageSize: 10 })}
        >
          {t('reset')}
        </Button>
      </div>
      {reversed && <FieldError>{t('reversedRange')}</FieldError>}
    </form>
  )
}

/** The URL may carry any size up to 100 (page.tsx:17-20); the list shows it beside today's four. */
function sizesWith(current: number): number[] {
  return [...new Set([...PAGE_SIZES, current])].sort((a, b) => a - b)
}

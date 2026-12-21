import { Download } from 'lucide-react'
import { type ReactNode, type SubmitEvent, useState } from 'react'
import { toast } from 'sonner'
import { useFormatter, useTranslations } from 'use-intl'

import {
  dashboardStaffLoginsAll,
  useDashboardStaff,
  useDashboardStaffLogins,
} from '@/api/generated/dashboard/dashboard'
import type { LoginRow, StaffDashboard as Landing } from '@/api/generated/model'
import { Figure } from '@/components/dashboard/kpi-cards'
import { PageHeader } from '@/components/page-header'
import { Pager } from '@/components/pager'
import { SimpleSelect } from '@/components/simple-select'
import { TableMessage, TableSkeleton } from '@/components/table-states'
import { Button } from '@/components/ui/button'
import { Card, CardAction, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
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
import { toNumber, useDashboardFormat } from '@/lib/dashboard/format'
import { useFormatDate } from '@/lib/format'
import {
  type Cell,
  downloadSheet,
  ipShown,
  PAGE_SIZES,
  type StaffSearch,
  userShown,
} from '@/lib/staff-dashboard'

type Method = 'defra' | 'ghg_protocol'

/** The staff landing (navigation.md, Screens): cards, the newest records and login history. */
export function StaffDashboard({
  search,
  onSearch,
}: {
  search: StaffSearch
  onSearch: (next: StaffSearch) => void
}) {
  const t = useTranslations('admin.dashboard')
  const landing = useDashboardStaff()
  return (
    <>
      <PageHeader title={t('title')} />
      <div className="grid gap-4">
        <Cards landing={landing.data} failed={landing.isError} />
        <RecentTables landing={landing.data} loading={landing.isPending} failed={landing.isError} />
        <LoginActivity search={search} onSearch={onSearch} />
      </div>
    </>
  )
}

function Cards({ landing, failed }: { landing?: Landing; failed: boolean }) {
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
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
      <Tile title={t('organizations')} value={count(landing?.organizations)} />
      <Tile title={t('sites')} value={count(landing?.sites)} />
      <Tile title={t('users')} value={count(landing?.users)} />
      <Tile title={t('ghg')} value={ghg} unit={t('unit')}>
        <ToggleGroup
          aria-label={t('method')}
          variant="outline"
          size="sm"
          spacing={0}
          className="mt-1"
          value={[method]}
          onValueChange={(next) => {
            const picked = next[0]
            if (picked === 'defra' || picked === 'ghg_protocol') setMethod(picked)
          }}
        >
          <ToggleGroupItem value="defra" className="px-3 text-xs">
            {t('defra')}
          </ToggleGroupItem>
          <ToggleGroupItem value="ghg_protocol" className="px-3 text-xs">
            {t('ghgProtocol')}
          </ToggleGroupItem>
        </ToggleGroup>
      </Tile>
    </div>
  )
}

function Tile({
  title,
  value,
  unit = '',
  children,
}: {
  title: string
  value?: string
  unit?: string
  children?: ReactNode
}) {
  return (
    <Card size="sm" className="gap-2 px-4">
      <h2 className="text-sm font-medium text-muted-foreground">{title}</h2>
      {value === undefined ? (
        <Skeleton className="h-8 w-24" />
      ) : (
        <Figure value={value} unit={unit} />
      )}
      {children}
    </Card>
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

function Section({
  title,
  headers,
  rows,
  loading,
  failed,
  skeletonRows,
  file,
  sheet,
}: {
  title: string
  headers: string[]
  rows: Cell[][]
  loading: boolean
  failed: boolean
  skeletonRows: number
  file: string
  sheet: string
}) {
  const tc = useTranslations('app.common')
  return (
    <Card size="sm">
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        <CardAction>
          <ExcelButton
            disabled={loading || failed}
            onClick={() =>
              void downloadSheet(file, sheet, headers, rows).catch(() =>
                toast.error(tc('somethingWrong')),
              )
            }
          />
        </CardAction>
      </CardHeader>
      <CardContent>
        <Table>
          <TableHeader>
            <TableRow>
              {headers.map((header) => (
                <TableHead key={header}>{header}</TableHead>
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
              rows.map((row, index) => (
                <TableRow key={index}>
                  {row.map((cell, column) => (
                    <TableCell key={column} className="max-w-80 whitespace-normal">
                      {cell}
                    </TableCell>
                  ))}
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  )
}

/** Dashboard.tsx:229-286: each file holds the rows on screen. */
function RecentTables({
  landing,
  loading,
  failed,
}: {
  landing?: Landing
  loading: boolean
  failed: boolean
}) {
  const t = useTranslations('admin.dashboard')
  const date = useFormatDate()
  const c = (key: string) => t(`columns.${key}`)
  const orgs = {
    headers: [
      c('date'),
      c('organization'),
      c('description'),
      c('measurementYear'),
      c('expiryDate'),
    ],
    rows: (landing?.recentOrganizations ?? []).map((o) => [
      date(o.createdAt),
      o.companyName,
      o.about,
      o.measurementYear,
      date(o.expiryDate),
    ]),
  }
  const sites = {
    headers: [c('date'), c('organization'), c('site'), c('measurementYear'), c('expiryDate')],
    rows: (landing?.recentSites ?? []).map((s) => [
      date(s.createdAt),
      s.companyName ?? '',
      s.name,
      s.measurementYear ?? '',
      date(s.expiryDate),
    ]),
  }
  const users = {
    headers: [c('date'), c('organization'), c('name'), c('email'), c('active')],
    rows: (landing?.recentUsers ?? []).map((u) => [
      date(u.createdAt),
      u.companyName ?? '',
      u.name,
      u.email,
      u.isActive ? t('activeTrue') : t('activeFalse'),
    ]),
  }
  const state = { loading, failed }
  return (
    <>
      <Section
        title={t('sections.organizations')}
        {...orgs}
        {...state}
        skeletonRows={5}
        file="latest-organizations-additions"
        sheet="Organizations"
      />
      <Section
        title={t('sections.sites')}
        {...sites}
        {...state}
        skeletonRows={10}
        file="latest-sites-additions"
        sheet="Sites"
      />
      <Section
        title={t('sections.users')}
        {...users}
        {...state}
        skeletonRows={10}
        file="latest-users-additions"
        sheet="Users"
      />
    </>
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
  const tc = useTranslations('app.common')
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
    <Card size="sm">
      <CardHeader>
        <CardTitle>{t('sections.logins')}</CardTitle>
        <CardAction>
          <ExcelButton onClick={() => void exportAll()} pending={exporting} />
        </CardAction>
      </CardHeader>
      <CardContent className="grid gap-3">
        <DateFilter key={`${range.from}|${range.to}`} search={search} onSearch={onSearch} />
        <Table>
          <TableHeader>
            <TableRow>
              {headers.map((header) => (
                <TableHead key={header}>{header}</TableHead>
              ))}
            </TableRow>
          </TableHeader>
          <TableBody>
            {logins.isPending ? (
              <TableSkeleton columns={headers.length} rows={search.pageSize} />
            ) : logins.isError ? (
              <TableMessage columns={headers.length}>{tc('loadFailed')}</TableMessage>
            ) : data && data.items.length > 0 ? (
              data.items.map((row) => (
                <TableRow key={row.id}>
                  {cells(row).map((cell, column) => (
                    <TableCell key={column}>{cell}</TableCell>
                  ))}
                </TableRow>
              ))
            ) : (
              <TableMessage columns={headers.length}>{tc('noRecord')}</TableMessage>
            )}
          </TableBody>
        </Table>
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
      </CardContent>
    </Card>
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
        <Button type="submit">{t('apply')}</Button>
        <Button
          type="button"
          variant="outline"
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

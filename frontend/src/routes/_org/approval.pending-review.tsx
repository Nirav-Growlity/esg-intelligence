import { createFileRoute, Link, redirect } from '@tanstack/react-router'
import { useFormatter, useTranslations } from 'use-intl'

import { useApprovalsGhgPendingReview } from '@/api/generated/approvals/approvals'
import { PageHeader } from '@/components/page-header'
import { TableMessage, TableSkeleton } from '@/components/table-states'
import { Badge } from '@/components/ui/badge'
import { buttonVariants } from '@/components/ui/button'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { FIRST_YEAR } from '@/lib/approvals/queue'
import { errorMessage } from '@/lib/errors'
import { loadSession } from '@/lib/session'

interface Search {
  tab?: 'ghg'
  year?: number
  month?: number
}

const ORG_ADMIN = 'org_admin'

/** The org admin's GHG entries waiting for review, per site and month (approvals.md,
 * `/approval/pending-review`). A year and month narrow the list, with "Show all" to clear. */
export const Route = createFileRoute('/_org/approval/pending-review')({
  validateSearch: (s): Search => ({
    tab: 'ghg',
    year: Number(s.year) > 0 ? Number(s.year) : undefined,
    month: Number(s.month) > 0 ? Number(s.month) : undefined,
  }),
  beforeLoad: async ({ context }) => {
    const session = await loadSession(context.queryClient)
    if (session?.user.role !== ORG_ADMIN) throw redirect({ to: '/sites' })
  },
  component: PendingReviewPage,
})

function PendingReviewPage() {
  const t = useTranslations('approvals.pendingReview')
  const tc = useTranslations('app.common')
  const format = useFormatter()
  const { year, month } = Route.useSearch()
  const summary = useApprovalsGhgPendingReview()
  const filtered = year !== undefined
  const thisYear = new Date().getFullYear()
  const rows = (summary.data?.rows ?? []).filter(
    (r) => !filtered || (r.year === year && (month === undefined || r.month === month)),
  )
  const total = rows.reduce((sum, r) => sum + r.total, 0)
  const enabled = summary.data?.enabled ?? true
  const period = (y: number, m: number) =>
    m >= 1 && m <= 12
      ? format.dateTime(new Date(Date.UTC(y, m - 1, 15)), {
          month: 'short',
          year: 'numeric',
          timeZone: 'UTC',
        })
      : `— ${y}`
  const columns = 4

  return (
    <>
      <PageHeader
        title={t('title')}
        actions={
          summary.data?.enabled && (
            <>
              {filtered && (
                <Link
                  to="/approval/pending-review"
                  search={{ tab: 'ghg' }}
                  className={buttonVariants({ variant: 'link', size: 'sm' })}
                >
                  {t('showAll')}
                </Link>
              )}
              <Badge
                variant="outline"
                className="h-7 border-warning/40 bg-warning/10 px-3 text-warning"
              >
                {t('badge', { count: total })}
              </Badge>
            </>
          )
        }
      />
      <div className="overflow-x-auto rounded-[14px] border bg-card">
        <Table>
          <TableHeader>
            <TableRow className="bg-muted/50 hover:bg-muted/50">
              <TableHead>{t('columns.site')}</TableHead>
              <TableHead>{t('columns.monthYear')}</TableHead>
              <TableHead className="text-right">{t('columns.inReview')}</TableHead>
              <TableHead className="w-32 text-right">{t('columns.actions')}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {summary.isPending ? (
              <TableSkeleton columns={columns} />
            ) : summary.isError ? (
              <TableMessage columns={columns}>
                {errorMessage(summary.error, tc('loadFailed'))}
              </TableMessage>
            ) : !enabled ? (
              <TableMessage columns={columns}>{t('off')}</TableMessage>
            ) : !rows.length ? (
              <TableMessage columns={columns}>{t('empty')}</TableMessage>
            ) : (
              rows.map((row) => {
                const linkable =
                  row.month >= 1 &&
                  row.month <= 12 &&
                  row.year >= FIRST_YEAR &&
                  row.year <= thisYear
                return (
                  <TableRow key={`${row.siteId}-${row.year}-${row.month}`}>
                    <TableCell className="font-medium">{row.siteName}</TableCell>
                    <TableCell className="whitespace-nowrap tabular-nums">
                      {period(row.year, row.month)}
                    </TableCell>
                    <TableCell className="text-right font-semibold tabular-nums">
                      {row.total}
                    </TableCell>
                    <TableCell className="text-right">
                      {linkable ? (
                        <Link
                          to="/approval/ghg-emission/$siteId"
                          params={{ siteId: row.siteId }}
                          search={{ year: row.year, month: row.month }}
                          aria-label={t('verifyLabel', {
                            site: row.siteName,
                            period: period(row.year, row.month),
                          })}
                          className={buttonVariants({ variant: 'outline', size: 'sm' })}
                        >
                          {t('verify')}
                        </Link>
                      ) : (
                        <span className="text-xs text-muted-foreground">{t('invalidMonth')}</span>
                      )}
                    </TableCell>
                  </TableRow>
                )
              })
            )}
          </TableBody>
        </Table>
      </div>
    </>
  )
}

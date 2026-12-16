import { ChevronRight, FileX } from 'lucide-react'
import { useTranslations } from 'use-intl'

import type {
  GhgReportPreview,
  GhgReportQuestion,
  GhgReportScope,
  GhgReportTable,
} from '@/api/generated/model'
import { Card } from '@/components/ui/card'
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible'
import { Empty, EmptyHeader, EmptyMedia, EmptyTitle } from '@/components/ui/empty'
import { Skeleton } from '@/components/ui/skeleton'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { toNumber } from '@/lib/dashboard/format'
import { useAmount } from '@/lib/ghg/api'
import { cn } from '@/lib/utils'

/** The report body: header details, the emission figures, then every scope's questions with
 * their entry tables, cells as the PDF prints them. Totals show two decimals, as today's page. */
export function GhgReportView({ report, stale }: { report: GhgReportPreview; stale: boolean }) {
  const t = useTranslations('reports.ghg')
  const scopes = report.scopes.filter((scope) => scope.questions.length > 0)
  return (
    <div
      className={cn('grid gap-6 transition-opacity', stale && 'opacity-60')}
      aria-busy={stale || undefined}
    >
      <section aria-label={t('details')}>
        <Card size="sm" className="px-4">
          <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {/* Labels repeat: today's header has two "Reporting Period" lines. */}
            {report.details.map((detail, i) => (
              <div key={i} className="grid min-w-0 content-start gap-0.5">
                <dt className="text-xs text-muted-foreground">{detail.label.replace(/:$/, '')}</dt>
                <dd className="text-sm font-medium break-words">{detail.value}</dd>
              </div>
            ))}
          </dl>
        </Card>
      </section>

      <Figures report={report} />

      {scopes.length === 0 ? (
        <Empty className="py-14">
          <EmptyHeader>
            <EmptyMedia variant="icon" className="size-12 rounded-full text-muted-foreground">
              <FileX className="size-5" aria-hidden />
            </EmptyMedia>
            <EmptyTitle>{t('noData')}</EmptyTitle>
          </EmptyHeader>
        </Empty>
      ) : (
        scopes.map((scope) => <ScopeSection key={scope.scope} scope={scope} />)
      )}
    </div>
  )
}

/** The PDF's "Scope Emission" cards as one ledger: each figure a cell, hairlines between. */
function Figures({ report }: { report: GhgReportPreview }) {
  const t = useTranslations('reports.ghg')
  const amount = useAmount()
  return (
    <section aria-label={t('summary')}>
      <Card className="py-0">
        {/* Each cell's outline draws the hairline in the 1px gap; the card clips the outer edge,
            so a part-filled last row shows the card, not a grey block. */}
        <dl className="grid grid-cols-1 gap-px min-[420px]:grid-cols-2 md:grid-cols-3 xl:grid-cols-[repeat(auto-fit,minmax(10rem,1fr))]">
          {report.cards.map((card) => (
            <div
              key={card.label}
              className="grid content-start gap-1 px-4 py-3.5 outline outline-border"
            >
              <dt className="text-xs text-muted-foreground">{card.label}</dt>
              <dd className="flex flex-wrap items-baseline gap-x-1.5">
                <span className="text-xl leading-tight font-semibold tracking-[-0.02em] tabular-nums">
                  {amount(toNumber(card.value))}
                </span>
                <span className="text-xs text-muted-foreground">{t('unit')}</span>
              </dd>
            </div>
          ))}
        </dl>
      </Card>
    </section>
  )
}

function ScopeSection({ scope }: { scope: GhgReportScope }) {
  const t = useTranslations('reports.ghg')
  const amount = useAmount()
  const headingId = `scope-${scope.scope.replace(/\W+/g, '-')}`
  return (
    <section aria-labelledby={headingId} className="grid gap-3">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <h2 id={headingId} className="text-base font-semibold tracking-[-0.01em]">
          {scope.label}
        </h2>
        <p className="text-sm text-muted-foreground">
          <span className="font-semibold text-foreground tabular-nums">
            {amount(toNumber(scope.total))}
          </span>{' '}
          {t('unit')}
        </p>
      </div>
      <Card className="gap-0 py-0">
        <ul className="divide-y">
          {scope.questions.map((question) => (
            <li key={question.code}>
              <QuestionBlock question={question} />
            </li>
          ))}
        </ul>
      </Card>
    </section>
  )
}

function QuestionBlock({ question }: { question: GhgReportQuestion }) {
  const t = useTranslations('reports.ghg')
  const amount = useAmount()
  const tables = question.tables.filter((table) => table.rows.length > 0)
  const total = (
    <span className="text-xs text-muted-foreground sm:text-sm">
      {question.totalLabel}:{' '}
      <span className="font-semibold text-foreground tabular-nums">
        {amount(toNumber(question.total))}
      </span>{' '}
      {t('unit')}
    </span>
  )
  if (tables.length === 0) {
    return (
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 py-3 pr-4 pl-10">
        <span className="font-medium">{question.name}</span>
        {total}
      </div>
    )
  }
  return (
    <Collapsible>
      <CollapsibleTrigger className="group/q flex w-full flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3 text-left outline-none hover:bg-muted/60 focus-visible:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:ring-inset">
        <span className="flex min-w-0 flex-1 basis-48 items-center gap-2">
          <ChevronRight
            className="size-4 shrink-0 text-muted-foreground transition-transform group-data-[panel-open]/q:rotate-90 motion-reduce:transition-none"
            aria-hidden
          />
          <span className="font-medium">{question.name}</span>
        </span>
        {total}
      </CollapsibleTrigger>
      <CollapsibleContent className="grid gap-4 border-t bg-muted/30 px-4 py-4">
        {tables.map((table) => (
          <EntryTable
            key={table.methodology ?? 'all'}
            table={table}
            showMethodology={question.isProtocol}
          />
        ))}
      </CollapsibleContent>
    </Collapsible>
  )
}

function EntryTable({
  table,
  showMethodology,
}: {
  table: GhgReportTable
  showMethodology: boolean
}) {
  const t = useTranslations('reports.ghg')
  const amount = useAmount()
  return (
    <div className="grid gap-2">
      {showMethodology && table.methodologyLabel && (
        <div className="flex flex-wrap items-baseline justify-between gap-x-4 text-sm">
          <span className="font-medium">{t('methodology', { label: table.methodologyLabel })}</span>
          {table.total !== null && (
            <span className="text-muted-foreground">
              <span className="font-semibold text-foreground tabular-nums">
                {amount(toNumber(table.total))}
              </span>{' '}
              {t('unit')}
            </span>
          )}
        </div>
      )}
      <div className="overflow-hidden rounded-[10px] bg-card ring-1 ring-foreground/10">
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              {table.columns.map((column, i) => (
                <TableHead
                  key={i}
                  className={cn('whitespace-nowrap', column.isNumeric && 'text-right')}
                >
                  {column.header}
                </TableHead>
              ))}
            </TableRow>
          </TableHeader>
          <TableBody>
            {table.rows.map((row, r) => (
              <TableRow key={r}>
                {row.map((cell, c) => (
                  <TableCell
                    key={c}
                    className={cn(
                      table.columns[c]?.isNumeric && 'text-right tabular-nums',
                      'max-w-72 whitespace-normal',
                    )}
                  >
                    {cell}
                  </TableCell>
                ))}
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
    </div>
  )
}

export function GhgReportSkeleton() {
  return (
    <div className="grid gap-6" aria-hidden>
      <Card size="sm" className="px-4">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {Array.from({ length: 8 }, (_, i) => (
            <div key={i} className="grid gap-1.5">
              <Skeleton className="h-3 w-20" />
              <Skeleton className="h-4 w-36" />
            </div>
          ))}
        </div>
      </Card>
      <Card className="px-4">
        <div className="grid gap-4 sm:grid-cols-3 xl:grid-cols-6">
          {Array.from({ length: 6 }, (_, i) => (
            <div key={i} className="grid gap-2">
              <Skeleton className="h-3 w-24" />
              <Skeleton className="h-6 w-28" />
            </div>
          ))}
        </div>
      </Card>
      <Skeleton className="h-40 w-full rounded-xl" />
    </div>
  )
}

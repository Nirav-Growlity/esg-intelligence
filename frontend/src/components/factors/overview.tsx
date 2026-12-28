import { keepPreviousData } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { ChevronRight, FileUp } from 'lucide-react'
import { useState } from 'react'
import { useTranslations } from 'use-intl'

import { useFactorsCatalog, useFactorsOverview } from '@/api/generated/factors/factors'
import type { OpenDraft, QuestionStatus } from '@/api/generated/model'
import { PageSection } from '@/components/admin/page-section'
import { StatusBadge } from '@/components/approvals/status'
import { DraftStatus } from '@/components/factors/draft-status'
import { MethodPicker, YearPicker } from '@/components/factors/factor-filters'
import { ImportDialog } from '@/components/factors/import-dialog'
import { PageHeader } from '@/components/page-header'
import { TableMessage, TableSkeleton } from '@/components/table-states'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { errorMessage } from '@/lib/errors'
import { type FactorSearch, type Method, METHODS, openingStep, openingYear } from '@/lib/factors'
import { useFormatDate } from '@/lib/format'
import { useSession } from '@/lib/session'
import { cn } from '@/lib/utils'

/** Emission factors at a glance: every open draft first, then what each question serves in the
 * chosen method and year (ADR 0039). */
export function FactorsOverview({
  search,
  onSearch,
}: {
  search: FactorSearch
  onSearch: (next: FactorSearch) => void
}) {
  const t = useTranslations('factors')
  const tc = useTranslations('app.common')
  const manages = (useSession().staff?.grants ?? []).includes('emission_factors.manage')
  const { method } = search
  const catalog = useFactorsCatalog({ method })
  const years = catalog.data?.years ?? []
  const year = openingYear(years, search.year, new Date())
  const overview = useFactorsOverview(
    { method, year: year ?? 0 },
    { query: { enabled: year !== undefined, placeholderData: keepPreviousData } },
  )
  const [importing, setImporting] = useState(false)
  const problem = catalog.error ?? overview.error
  const drafts = overview.data?.drafts ?? []

  return (
    <>
      <PageHeader
        title={t('title')}
        actions={
          manages &&
          method === 'defra' && (
            <Button variant="outline" onClick={() => setImporting(true)}>
              <FileUp data-icon="inline-start" />
              {t('import.button')}
            </Button>
          )
        }
      />
      <div className="grid gap-8">
        {drafts.length > 0 && (
          <PageSection
            title={t('overview.openDrafts')}
            badge={<Badge variant="secondary">{drafts.length}</Badge>}
            className="animate-reveal"
          >
            <ul className="divide-y overflow-hidden rounded-xl border bg-card">
              {drafts.map((draft) => (
                <li key={draft.id}>
                  <DraftLink draft={draft} manages={manages} />
                </li>
              ))}
            </ul>
          </PageSection>
        )}
        <PageSection
          title={t('overview.questions')}
          actions={
            <>
              <MethodPicker method={method} onChange={(next) => onSearch({ method: next, year })} />
              <YearPicker
                year={year}
                years={years}
                onChange={(next) => onSearch({ method, year: next })}
              />
            </>
          }
        >
          <div className="overflow-x-auto rounded-xl border bg-card">
            <Table
              aria-busy={overview.isPlaceholderData}
              className={cn(
                'min-w-[36rem] transition-opacity',
                overview.isPlaceholderData && 'opacity-60',
              )}
            >
              <TableHeader>
                <TableRow className="bg-muted/50 hover:bg-muted/50">
                  <TableHead>{t('question')}</TableHead>
                  <TableHead>{t('overview.published')}</TableHead>
                  <TableHead>{t('draft.title')}</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {problem ? (
                  <TableMessage columns={3}>{errorMessage(problem, tc('loadFailed'))}</TableMessage>
                ) : !overview.data ? (
                  <TableSkeleton columns={3} rows={10} plain />
                ) : !overview.data.questions.length ? (
                  <TableMessage columns={3}>{t('empty')}</TableMessage>
                ) : (
                  overview.data.questions.map((question) => (
                    <QuestionRow
                      key={question.code}
                      question={question}
                      method={method}
                      year={year}
                      manages={manages}
                    />
                  ))
                )}
              </TableBody>
            </Table>
          </div>
        </PageSection>
      </div>
      {manages && <ImportDialog open={importing} onOpenChange={setImporting} />}
    </>
  )
}

function DraftLink({ draft, manages }: { draft: OpenDraft; manages: boolean }) {
  const t = useTranslations('factors')
  const method: Method = METHODS.find((m) => m === draft.method) ?? 'defra'
  return (
    <Link
      to="/admin/emission-factors/$question/$step"
      params={{ question: draft.questionCode, step: openingStep(draft.status, { manages }) }}
      search={{ method, year: draft.year }}
      className="flex flex-wrap items-center gap-x-4 gap-y-1.5 px-4 py-3 text-sm transition-colors outline-none hover:bg-muted/50 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:ring-inset"
    >
      <span className="min-w-0 flex-[1_1_16rem]">
        <span className="block font-medium [overflow-wrap:anywhere]">
          {t('questionOption', { code: draft.questionCode, title: draft.title })}
        </span>
        <span className="block text-xs text-muted-foreground tabular-nums">
          {[
            `${t(`methods.${method}`)} ${draft.year}`,
            t('revision', { revision: draft.revision }),
            t('overview.changes', { count: draft.changed }),
            ...draft.contributors.map((person) => person.name),
          ].join(', ')}
        </span>
      </span>
      {draft.warnings > 0 && (
        <StatusBadge tone="warning">{t('overview.over', { count: draft.warnings })}</StatusBadge>
      )}
      <DraftStatus status={draft.status} />
      <ChevronRight aria-hidden className="size-4 text-muted-foreground max-sm:hidden" />
    </Link>
  )
}

function QuestionRow({
  question,
  method,
  year,
  manages,
}: {
  question: QuestionStatus
  method: Method
  year: number | undefined
  manages: boolean
}) {
  const t = useTranslations('factors')
  const formatDate = useFormatDate()
  const { code, title, inEffect, draft } = question
  return (
    <TableRow>
      <TableCell className="whitespace-normal">
        <Link
          to="/admin/emission-factors/$question"
          params={{ question: code }}
          search={{ method, year }}
          className="rounded-sm font-medium outline-none hover:text-primary hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
        >
          {t('questionOption', { code, title })}
        </Link>
      </TableCell>
      <TableCell className="tabular-nums">
        {inEffect ? (
          <span className="flex flex-wrap items-center gap-x-2 gap-y-1">
            {t('revision', { revision: inEffect.revision })}
            {inEffect.publishedAt && (
              <span className="text-muted-foreground">{formatDate(inEffect.publishedAt)}</span>
            )}
            {inEffect.year !== year && (
              <Badge variant="outline">{t('fromYear', { year: inEffect.year })}</Badge>
            )}
          </span>
        ) : (
          <span className="text-muted-foreground">{t('noPublished')}</span>
        )}
      </TableCell>
      <TableCell className="tabular-nums">
        {draft && (
          <Link
            to="/admin/emission-factors/$question/$step"
            params={{ question: code, step: openingStep(draft.status, { manages }) }}
            search={{ method, year }}
            className="inline-flex items-center gap-2 rounded-sm outline-none hover:text-primary hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
          >
            <DraftStatus status={draft.status} />
            {t('revision', { revision: draft.revision })}
          </Link>
        )}
      </TableCell>
    </TableRow>
  )
}

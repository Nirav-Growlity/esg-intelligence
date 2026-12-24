import { ChevronRight } from 'lucide-react'
import type { ReactNode } from 'react'
import { useTranslations } from 'use-intl'

import { useFactorsSetDiff } from '@/api/generated/factors/factors'
import type {
  DiffView,
  FactorRef,
  ImportSummary,
  UnitRef,
  WorkbookRow,
} from '@/api/generated/model'
import { useFactorText } from '@/components/factors/hooks'
import { WorkbookRows } from '@/components/factors/workbook-rows'
import { TableSkeleton } from '@/components/table-states'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible'
import { Empty, EmptyDescription } from '@/components/ui/empty'
import { Skeleton } from '@/components/ui/skeleton'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { errorMessage } from '@/lib/errors'
import { formatPercent } from '@/lib/factors'
import { useFormatDate } from '@/lib/format'

/** What the draft changes against the set it was copied from, and what each import did. */
export function DraftChanges({ draftId }: { draftId: string }) {
  const tc = useTranslations('app.common')
  const diff = useFactorsSetDiff(draftId)
  if (diff.isPending) {
    return (
      <div className="grid gap-8">
        <div className="flex flex-wrap gap-2">
          {Array.from({ length: 3 }, (_, i) => (
            <Skeleton key={i} className="h-5 w-24 rounded-full" />
          ))}
        </div>
        <div className="grid gap-3">
          <Skeleton className="h-5 w-40" />
          <Frame>
            <Table>
              <TableHeader>
                <TableRow className="bg-muted/50 hover:bg-muted/50">
                  <TableHead colSpan={6} />
                </TableRow>
              </TableHeader>
              <TableBody>
                <TableSkeleton columns={6} rows={3} plain />
              </TableBody>
            </Table>
          </Frame>
        </div>
      </div>
    )
  }
  if (diff.isError) return <Message>{errorMessage(diff.error, tc('loadFailed'))}</Message>
  return <ChangesView diff={diff.data} />
}

function Message({ children }: { children: ReactNode }) {
  return (
    <Empty className="rounded-xl border p-6">
      <EmptyDescription>{children}</EmptyDescription>
    </Empty>
  )
}

function ChangesView({ diff }: { diff: DiffView }) {
  const t = useTranslations('factors.changes')
  const counts = [
    ['changed', diff.changed.length],
    ['addedContexts', diff.addedContexts.length],
    ['removedContexts', diff.removedContexts.length],
    ['addedUnits', diff.addedUnits.length],
    ['removedUnits', diff.removedUnits.length],
    ['addedSources', diff.addedSources.length],
    ['removedSources', diff.removedSources.length],
  ] as const
  const any = counts.some(([, n]) => n > 0)
  const choicesWithout = diff.choicesWithoutFactors ?? []
  const factorsWithout = diff.factorsWithoutChoices ?? []

  return (
    <div className="grid animate-reveal gap-8">
      {any ? (
        <ul className="flex flex-wrap gap-2" aria-label={t('changed')}>
          {counts
            .filter(([, n]) => n > 0)
            .map(([key, n]) => (
              <li key={key}>
                <Badge variant="secondary" className="tabular-nums">
                  {t(`summary.${key}`, { count: n })}
                </Badge>
              </li>
            ))}
        </ul>
      ) : (
        <Message>{t('none')}</Message>
      )}
      {diff.changed.length > 0 && (
        <Section title={t('changed')} count={diff.changed.length}>
          <ChangedTable diff={diff} />
        </Section>
      )}
      {diff.addedContexts.length > 0 && (
        <Section title={t('addedContexts')} count={diff.addedContexts.length}>
          <KeyList keys={diff.addedContexts} />
        </Section>
      )}
      {diff.removedContexts.length > 0 && (
        <Section title={t('removedContexts')} count={diff.removedContexts.length}>
          <KeyList keys={diff.removedContexts} />
        </Section>
      )}
      {diff.addedUnits.length > 0 && (
        <Section title={t('addedUnits')} count={diff.addedUnits.length}>
          <UnitTable units={diff.addedUnits} />
        </Section>
      )}
      {diff.removedUnits.length > 0 && (
        <Section title={t('removedUnits')} count={diff.removedUnits.length}>
          <UnitTable units={diff.removedUnits} />
        </Section>
      )}
      {diff.addedSources.length > 0 && (
        <Section title={t('addedSources')} count={diff.addedSources.length}>
          <SourceTable sources={diff.addedSources} />
        </Section>
      )}
      {diff.removedSources.length > 0 && (
        <Section title={t('removedSources')} count={diff.removedSources.length}>
          <SourceTable sources={diff.removedSources} />
        </Section>
      )}
      {choicesWithout.length > 0 && (
        <Section title={t('choicesWithoutFactors')} count={choicesWithout.length}>
          <KeyList keys={choicesWithout} />
        </Section>
      )}
      {factorsWithout.length > 0 && (
        <Section title={t('factorsWithoutChoices')} count={factorsWithout.length}>
          <KeyList keys={factorsWithout} />
        </Section>
      )}
      {diff.imports.length > 0 && (
        <Section title={t('imports')} count={diff.imports.length}>
          <div className="grid gap-4">
            {diff.imports.map((summary) => (
              <ImportBlock key={`${summary.sha256}-${summary.createdAt}`} summary={summary} />
            ))}
          </div>
        </Section>
      )}
    </div>
  )
}

function Section({
  title,
  count,
  children,
}: {
  title: string
  count: number
  children: ReactNode
}) {
  return (
    <section className="grid gap-3">
      <h3 className="flex items-baseline gap-2 text-sm font-medium">
        {title}
        <span className="font-normal text-muted-foreground tabular-nums">{count}</span>
      </h3>
      {children}
    </section>
  )
}

function KeyList({ keys }: { keys: string[] }) {
  return (
    <ul className="flex flex-wrap gap-1.5">
      {keys.map((key) => (
        <li key={key}>
          <Badge variant="outline" className="font-normal">
            {key}
          </Badge>
        </li>
      ))}
    </ul>
  )
}

function Frame({ children }: { children: ReactNode }) {
  return <div className="overflow-x-auto rounded-xl border bg-card">{children}</div>
}

function ChangedTable({ diff }: { diff: DiffView }) {
  const t = useTranslations('factors')
  const factorText = useFactorText()
  return (
    <Frame>
      <Table>
        <TableHeader>
          <TableRow className="bg-muted/50 hover:bg-muted/50">
            <TableHead>{t('columns.context')}</TableHead>
            <TableHead>{t('columns.unit')}</TableHead>
            <TableHead>{t('columns.source')}</TableHead>
            <TableHead className="text-right">{t('columns.old')}</TableHead>
            <TableHead className="text-right">{t('columns.new')}</TableHead>
            <TableHead className="text-right">{t('columns.change')}</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {diff.changed.map((change) => (
            <TableRow key={`${change.contextKey}|${change.unitKey}|${change.sourceKey}`}>
              <TableCell className="max-w-72 min-w-40 font-medium whitespace-normal">
                {contextLabel(change)}
              </TableCell>
              <TableCell className="text-muted-foreground">{change.unitLabel}</TableCell>
              <TableCell className="min-w-40 whitespace-normal">
                {change.name}
                {change.oldName !== change.name && (
                  <span className="block text-xs text-muted-foreground">
                    {t('changes.renamedFrom', { name: change.oldName })}
                  </span>
                )}
              </TableCell>
              <TableCell className="text-right text-muted-foreground tabular-nums">
                {factorText(change.oldFactor)}
              </TableCell>
              <TableCell className="text-right tabular-nums">{factorText(change.factor)}</TableCell>
              <TableCell className="text-right whitespace-nowrap tabular-nums">
                <span className="inline-flex items-center justify-end gap-2">
                  {change.warn && <Badge variant="destructive">{t('changes.warn')}</Badge>}
                  {change.percent === null ? null : formatPercent(change.percent)}
                </span>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </Frame>
  )
}

function UnitTable({ units }: { units: UnitRef[] }) {
  const t = useTranslations('factors.columns')
  return (
    <Frame>
      <Table>
        <TableHeader>
          <TableRow className="bg-muted/50 hover:bg-muted/50">
            <TableHead>{t('context')}</TableHead>
            <TableHead>{t('unit')}</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {units.map((unit) => (
            <TableRow key={`${unit.contextKey}|${unit.unitKey}`}>
              <TableCell className="font-medium whitespace-normal">{contextLabel(unit)}</TableCell>
              <TableCell className="text-muted-foreground">{unit.unitKey}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </Frame>
  )
}

function SourceTable({ sources }: { sources: FactorRef[] }) {
  const t = useTranslations('factors.columns')
  const factorText = useFactorText()
  return (
    <Frame>
      <Table>
        <TableHeader>
          <TableRow className="bg-muted/50 hover:bg-muted/50">
            <TableHead>{t('context')}</TableHead>
            <TableHead>{t('unit')}</TableHead>
            <TableHead>{t('source')}</TableHead>
            <TableHead className="text-right">{t('factor')}</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {sources.map((source) => (
            <TableRow key={`${source.contextKey}|${source.unitKey}|${source.sourceKey}`}>
              <TableCell className="max-w-72 font-medium whitespace-normal">
                {contextLabel(source)}
              </TableCell>
              <TableCell className="text-muted-foreground">{source.unitLabel}</TableCell>
              <TableCell className="whitespace-normal">{source.name}</TableCell>
              <TableCell className="text-right tabular-nums">{factorText(source.factor)}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </Frame>
  )
}

function ImportBlock({ summary }: { summary: ImportSummary }) {
  const t = useTranslations('factors.changes')
  const formatDate = useFormatDate()
  const lists: { key: string; label: string; rows: WorkbookRow[]; showWas?: boolean }[] = [
    { key: 'empty', label: t('emptyRows'), rows: summary.empty },
    { key: 'renamed', label: t('renamedRows'), rows: summary.renamed, showWas: true },
    { key: 'missing', label: t('missingRows'), rows: summary.missing },
    { key: 'unmapped', label: t('unmappedRows'), rows: summary.unmapped },
  ]
  return (
    <div className="grid gap-3 rounded-xl border p-4">
      <div className="grid gap-0.5">
        <span className="font-medium break-all">{summary.fileName}</span>
        <span className="text-sm text-muted-foreground">
          {t('importMeta', { version: summary.version, sha: summary.sha256.slice(0, 12) })}
          {' · '}
          {formatDate(summary.createdAt, true)}
        </span>
        <span className="text-sm tabular-nums">
          {t('importCounts', { changed: summary.changed, unchanged: summary.unchanged })}
        </span>
      </div>
      <div className="grid gap-1">
        {lists
          .filter((list) => list.rows.length > 0)
          .map((list) => (
            <Collapsible key={list.key}>
              <CollapsibleTrigger
                render={
                  <Button
                    variant="ghost"
                    size="sm"
                    className="group/trigger -ml-2 w-fit justify-start"
                  />
                }
              >
                <ChevronRight className="transition-transform duration-200 ease-in-out group-data-[panel-open]/trigger:rotate-90" />
                {list.label}
                <span className="text-muted-foreground tabular-nums">{list.rows.length}</span>
              </CollapsibleTrigger>
              <CollapsibleContent className="pt-2 pb-3">
                <WorkbookRows rows={list.rows} showWas={list.showWas} />
              </CollapsibleContent>
            </Collapsible>
          ))}
      </div>
    </div>
  )
}

// Labels where the form has them, the raw key otherwise (forms without a unit field).
function contextLabel(item: { context: string[]; contextKey: string }): string {
  const labels = item.context.filter(Boolean)
  return labels.length > 0 ? labels.join(' · ') : item.contextKey
}

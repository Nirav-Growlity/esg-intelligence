import { Link } from '@tanstack/react-router'
import { ChevronRight, Factory, Lock, Search, SearchX, X } from 'lucide-react'
import { type ReactNode, useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { PageHeader } from '@/components/page-header'
import { SimpleSelect } from '@/components/simple-select'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Empty, EmptyContent, EmptyHeader, EmptyMedia, EmptyTitle } from '@/components/ui/empty'
import {
  InputGroup,
  InputGroupAddon,
  InputGroupButton,
  InputGroupInput,
} from '@/components/ui/input-group'
import type { FeatureStates } from '@/lib/access'
import { ALL_SITES } from '@/lib/dashboard/sites'
import { filterReports, type HubReport, hubReports, type StatusFilter } from '@/lib/reports/hub'
import { cn } from '@/lib/utils'

const STATUSES: { value: StatusFilter; key: string }[] = [
  { value: 'all', key: 'allStatuses' },
  { value: 'ready', key: 'available' },
  { value: 'upload_required', key: 'uploadRequired' },
  { value: 'in_development', key: 'comingSoon' },
]

/** `/reports`: the report library, filtered by text and status. */
export function ReportHub({ features }: { features: FeatureStates }) {
  const t = useTranslations('reports.hub')
  const [query, setQuery] = useState('')
  const [status, setStatus] = useState<StatusFilter>('all')
  const reports = hubReports(features, {
    ghgTitle: t('cards.ghgReport'),
    ghgCategory: t('cards.emissionsClimate'),
  })
  const shown = filterReports(reports, query, status)

  return (
    <>
      <PageHeader
        title={t('title')}
        actions={
          reports.length > 0 && (
            <>
              <InputGroup className="w-full sm:w-64">
                <InputGroupAddon>
                  <Search aria-hidden />
                </InputGroupAddon>
                <InputGroupInput
                  type="search"
                  aria-label={t('search')}
                  placeholder={t('search')}
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                />
                {query && (
                  <InputGroupAddon align="inline-end">
                    <InputGroupButton
                      size="icon-xs"
                      aria-label={t('clearSearch')}
                      onClick={() => setQuery('')}
                    >
                      <X />
                    </InputGroupButton>
                  </InputGroupAddon>
                )}
              </InputGroup>
              <SimpleSelect
                aria-label={t('status')}
                className="w-40"
                value={status}
                options={STATUSES.map((s) => ({ value: s.value, label: t(s.key) }))}
                onChange={(next) => setStatus((next || 'all') as StatusFilter)}
              />
            </>
          )
        }
      />
      {reports.length === 0 ? (
        <HubEmpty icon={Lock} title={t('noReportsAvailable')} />
      ) : shown.length === 0 ? (
        <HubEmpty
          icon={SearchX}
          title={t('noReportsMatch')}
          action={
            <Button
              variant="outline"
              onClick={() => {
                setQuery('')
                setStatus('all')
              }}
            >
              {t('resetAllFilters')}
            </Button>
          }
        />
      ) : (
        <Card className="gap-0 py-0">
          <ul className="divide-y">
            {shown.map((report) => (
              <li key={report.id}>
                <ReportRow report={report} />
              </li>
            ))}
          </ul>
        </Card>
      )}
    </>
  )
}

const ROW =
  'group flex w-full items-center gap-4 px-4 py-3.5 text-left outline-none transition-colors focus-visible:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:ring-inset'

function ReportRow({ report }: { report: HubReport }) {
  const t = useTranslations('reports')
  const body = (
    <>
      <span
        className={cn(
          'flex size-10 shrink-0 items-center justify-center rounded-[10px]',
          report.locked
            ? 'bg-muted text-muted-foreground'
            : 'bg-accent text-accent-foreground transition-colors group-hover:bg-primary group-hover:text-primary-foreground',
        )}
      >
        <Factory className="size-5" strokeWidth={1.75} aria-hidden />
      </span>
      <span className="grid min-w-0 flex-1 gap-0.5">
        <span className="truncate font-medium text-foreground">{report.title}</span>
        <span className="truncate text-xs text-muted-foreground">{report.category}</span>
      </span>
      {report.locked ? (
        <span className="flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
          <Lock className="size-3.5" aria-hidden />
          {t('hub.locked')}
        </span>
      ) : (
        <>
          <span className="hidden items-center gap-1.5 text-xs text-muted-foreground sm:flex">
            <span className="size-1.5 rounded-full bg-success" aria-hidden />
            {t('hub.available')}
          </span>
          <ChevronRight
            className="size-4 text-muted-foreground transition-transform group-hover:translate-x-0.5 group-hover:text-foreground motion-reduce:transition-none"
            aria-hidden
          />
        </>
      )}
    </>
  )
  if (report.locked) {
    return (
      <button
        type="button"
        aria-disabled="true"
        className={cn(ROW, 'cursor-not-allowed')}
        onClick={() => toast.info(t('locked'))}
      >
        {body}
      </button>
    )
  }
  return (
    <Link
      to="/ghg-emission/report/$site"
      params={{ site: ALL_SITES }}
      className={cn(ROW, 'hover:bg-muted/60')}
    >
      {body}
    </Link>
  )
}

function HubEmpty({
  icon: Icon,
  title,
  action,
}: {
  icon: typeof Lock
  title: string
  action?: ReactNode
}) {
  return (
    <Empty className="mx-auto max-w-md py-16">
      <EmptyHeader>
        <EmptyMedia variant="icon" className="size-12 rounded-full text-muted-foreground">
          <Icon className="size-5" aria-hidden />
        </EmptyMedia>
        <EmptyTitle>{title}</EmptyTitle>
      </EmptyHeader>
      {action && <EmptyContent>{action}</EmptyContent>}
    </Empty>
  )
}

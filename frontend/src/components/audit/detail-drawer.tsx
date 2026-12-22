import { Check, Copy, Download, History, Layers } from 'lucide-react'
import { type ReactNode, useState } from 'react'
import { useTranslations } from 'use-intl'

import type { LogDetail, Snapshot } from '@/api/generated/model'
import { SwapIcon } from '@/components/swap-icon'
import { Button } from '@/components/ui/button'
import { Sheet, SheetContent, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import { Skeleton } from '@/components/ui/skeleton'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import type { AuditSearch } from '@/lib/audit'
import { errorMessage } from '@/lib/errors'
import { useFormatDate } from '@/lib/format'

import { type OpenLog, useLog, type Variant } from './api'
import { useAuditLabels } from './labels'

interface Props {
  variant: Variant
  log: OpenLog | null
  onClose: () => void
  onFilter: (patch: AuditSearch) => void
}

export function DetailDrawer({
  variant,
  log,
  onClose,
  onFilter,
  children,
}: Props & { children?: ReactNode }) {
  const t = useTranslations('audit.drawer')
  return (
    <Sheet open={log !== null} onOpenChange={(open) => !open && onClose()}>
      <SheetContent className="w-full gap-0 overflow-y-auto sm:max-w-xl">
        <SheetHeader className="border-b">
          <SheetTitle>{t('title')}</SheetTitle>
        </SheetHeader>
        <div className="p-4">
          {children}
          <LogDetails
            variant={variant}
            log={log}
            onFilter={(patch) => {
              onClose()
              onFilter(patch)
            }}
          />
        </div>
      </SheetContent>
    </Sheet>
  )
}

/** One log in full, in the drawer or beside the list. */
export function LogDetails({ variant, log, onFilter }: Omit<Props, 'onClose'>) {
  const tc = useTranslations('app.common')
  const { data, error, isPending } = useLog(variant, log)
  if (isPending) {
    return (
      <div className="grid gap-3">
        <Skeleton className="h-5 w-3/4" />
        <Skeleton className="h-4 w-1/2" />
        <Skeleton className="h-32 w-full" />
      </div>
    )
  }
  if (error) return <p className="text-destructive">{errorMessage(error, tc('loadFailed'))}</p>
  return (
    <div className="animate-reveal">
      <DetailBody log={data} platform={variant !== 'org'} onFilter={onFilter} />
    </div>
  )
}

function DetailBody({
  log,
  platform,
  onFilter,
}: {
  log: LogDetail
  platform: boolean
  onFilter: (patch: AuditSearch) => void
}) {
  const t = useTranslations('audit')
  const labels = useAuditLabels()
  const formatDate = useFormatDate()

  const person = log.impersonatorName
    ? `${log.impersonatorName} ${t('drawer.as')} ${log.actorName ?? ''}`
    : (log.actorName ?? '')

  const details = (
    <div className="grid gap-5">
      <p className="text-base font-medium text-pretty">{log.summary}</p>
      <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2">
        <Meta label={t('drawer.time')}>{formatDate(log.actionAt, true)}</Meta>
        <Meta label={t('drawer.person')}>
          {person}
          {log.impersonatorName && (
            <span className="block text-xs text-muted-foreground">
              {t('drawer.viaGrowlitySupport')}
            </span>
          )}
          {log.agentName && (
            <span className="block text-xs text-muted-foreground">
              {t('drawer.viaAgent', { agent: log.agentName })}
            </span>
          )}
        </Meta>
        {log.actorRole && <Meta label={t('drawer.role')}>{labels.role(log.actorRole)}</Meta>}
        <Meta label={t('drawer.action')}>{labels.action(log.action)}</Meta>
        <Meta label={t('drawer.module')}>{labels.module(log.module)}</Meta>
        {log.objectType && (
          <Meta label={t('drawer.record')}>{labels.objectType(log.objectType)}</Meta>
        )}
        {log.orgName && <Meta label={t('tableHeaders.organization')}>{log.orgName}</Meta>}
        {log.siteName && <Meta label={t('tableHeaders.site')}>{log.siteName}</Meta>}
        {log.quesLabel && <Meta label={t('drawer.question')}>{log.quesLabel}</Meta>}
        {log.periodStart && (
          <Meta label={t('drawer.reportingPeriod')}>{formatDate(log.periodStart)}</Meta>
        )}
        <Meta label={t('drawer.source')}>{labels.source(log.source)}</Meta>
      </dl>

      <FieldDiff log={log} />

      <div className="flex flex-wrap gap-2">
        {log.objectId && (
          <Button
            variant="outline"
            size="sm"
            onClick={() => onFilter({ objectType: log.objectType, objectId: log.objectId ?? '' })}
          >
            <History data-icon="inline-start" />
            {t('drawer.openRecordHistory')}
          </Button>
        )}
        {log.requestId && (
          <Button
            variant="outline"
            size="sm"
            onClick={() => onFilter({ requestId: log.requestId })}
          >
            <Layers data-icon="inline-start" />
            {t('drawer.showAllChangesFromSave')}
          </Button>
        )}
      </div>

      <Tabs defaultValue="new">
        <TabsList>
          <TabsTrigger value="new">{t('drawer.newSnapshot')}</TabsTrigger>
          <TabsTrigger value="old">{t('drawer.oldSnapshot')}</TabsTrigger>
        </TabsList>
        <TabsContent value="new">
          <SnapshotView snapshot={log.newData} name={`${log.id}-new`} />
        </TabsContent>
        <TabsContent value="old">
          <SnapshotView snapshot={log.oldData} name={`${log.id}-old`} />
        </TabsContent>
      </Tabs>
    </div>
  )

  if (!platform) return details
  return (
    <Tabs defaultValue="details">
      <TabsList className="mb-4">
        <TabsTrigger value="details">{t('drawer.details')}</TabsTrigger>
        <TabsTrigger value="advanced">{t('drawer.advanced')}</TabsTrigger>
      </TabsList>
      <TabsContent value="details">{details}</TabsContent>
      <TabsContent value="advanced">
        <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2">
          <Meta label={t('drawer.ipAddress')}>{log.ipAddress ?? '—'}</Meta>
          <Meta label={t('drawer.userAgent')}>
            <span className="break-all">{log.userAgent || '—'}</span>
          </Meta>
          <Meta label={t('drawer.requestId')}>
            <code className="text-xs break-all">{log.requestId || '—'}</code>
          </Meta>
          <Meta label={t('drawer.recordId')}>
            <code className="text-xs break-all">{log.objectId ?? '—'}</code>
          </Meta>
        </dl>
      </TabsContent>
    </Tabs>
  )
}

function Meta({ label, children }: { label: string; children: ReactNode }) {
  return (
    <>
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="min-w-0">{children}</dd>
    </>
  )
}

const asRecord = (value: unknown): Record<string, unknown> | null =>
  value && typeof value === 'object' && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : null

function FieldDiff({ log }: { log: LogDetail }) {
  const t = useTranslations('audit')
  const labels = useAuditLabels()
  const before = asRecord(log.oldData.data)
  const after = asRecord(log.newData.data)
  const fields = log.changedFields ?? []
  if (!fields.length || (!before && !after)) return null

  const show = (value: unknown) => {
    if (value === null || value === undefined || value === '') return '—'
    if (typeof value === 'boolean') return value ? t('values.yes') : t('values.no')
    if (typeof value === 'string') return value
    if (typeof value === 'number') return String(value)
    return JSON.stringify(value)
  }
  return (
    <div className="overflow-hidden rounded-lg border">
      <Table>
        <TableHeader className="bg-muted/60">
          <TableRow className="hover:bg-transparent">
            <TableHead className="px-3">{t('drawer.field')}</TableHead>
            <TableHead className="px-3">{t('drawer.before')}</TableHead>
            <TableHead className="px-3">{t('drawer.after')}</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {fields.map((field) => (
            <TableRow key={field} className="align-top hover:bg-transparent">
              <TableCell className="px-3 font-medium whitespace-normal">
                {labels.field(field)}
              </TableCell>
              <TableCell className="px-3 break-words whitespace-normal text-muted-foreground line-through decoration-destructive/50">
                {show(before?.[field])}
              </TableCell>
              <TableCell className="px-3 break-words whitespace-normal">
                {show(after?.[field])}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  )
}

function SnapshotView({ snapshot, name }: { snapshot: Snapshot; name: string }) {
  const t = useTranslations('audit.drawer')
  const [copied, setCopied] = useState(false)
  if (snapshot.data === null && !snapshot.preview) {
    return <p className="py-6 text-center text-muted-foreground">{t('noSnapshot')}</p>
  }
  const full = JSON.stringify(snapshot.data, null, 2)
  const text = snapshot.preview ?? full

  const copy = async () => {
    await navigator.clipboard.writeText(full)
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  }
  const download = () => {
    const url = URL.createObjectURL(new Blob([full], { type: 'application/json' }))
    const link = document.createElement('a')
    link.href = url
    link.download = `${name}.json`
    link.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="grid gap-2">
      {snapshot.truncated && <p className="text-xs text-warning">{t('truncated')}</p>}
      <pre className="max-h-80 overflow-auto rounded-lg bg-muted p-3 font-mono text-xs leading-relaxed">
        {text}
      </pre>
      <div className="flex gap-2">
        <Button variant="ghost" size="sm" onClick={() => void copy()}>
          <SwapIcon
            showOn={copied}
            on={<Check data-icon="inline-start" />}
            off={<Copy data-icon="inline-start" />}
          />
          {copied ? t('copied') : t('copyJson')}
        </Button>
        <Button variant="ghost" size="sm" onClick={download}>
          <Download data-icon="inline-start" />
          {t('downloadJson')}
        </Button>
      </div>
    </div>
  )
}

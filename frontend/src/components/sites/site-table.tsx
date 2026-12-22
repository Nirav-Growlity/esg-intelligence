import { Clock, Lock, LockOpen, MapPin, Pencil, Plus, Trash2 } from 'lucide-react'
import { type ReactNode, useRef, useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import type { SiteRow } from '@/api/generated/model'
import { ExpandingSearch } from '@/components/expanding-search'
import { DeleteSiteDialog, LockSiteDialog } from '@/components/sites/site-actions'
import { SiteDialog } from '@/components/sites/site-dialog'
import { SiteIcon } from '@/components/sites/site-icon'
import { SwapIcon } from '@/components/swap-icon'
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
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { useCountryName } from '@/lib/geo'
import { pulse } from '@/lib/motion'
import { atSiteLimit, useSiteSearch, useSiteTypeLabel } from '@/lib/sites'
import { cn } from '@/lib/utils'

export function SiteSearch({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const t = useTranslations('sites')
  return (
    <ExpandingSearch
      value={value}
      onChange={onChange}
      label={t('searchLabel')}
      placeholder={t('search')}
    />
  )
}

/** Code, name, type, the Locked and "Waiting for approval" chips and the address line: the
 * first cell of every list. As a card it leads with the type's icon and the name. */
function SiteCell({ site, waiting, card }: { site: SiteRow; waiting?: boolean; card?: boolean }) {
  const t = useTranslations('sites')
  const ta = useTranslations('approvals')
  const typeLabel = useSiteTypeLabel()
  const countryName = useCountryName()
  const place = [site.address, site.city, site.country && countryName(site.country)]
    .filter(Boolean)
    .join(', ')
  const chips = (
    <>
      {site.type && (
        <Badge variant="secondary" className="font-normal">
          {typeLabel(site.type)}
        </Badge>
      )}
      {site.status === 'locked' && (
        <Badge variant="outline" className="gap-1 font-normal">
          <Lock aria-hidden />
          {t('locked')}
        </Badge>
      )}
      {waiting && (
        <Badge variant="outline" className="gap-1 border-warning/40 font-normal text-warning">
          <Clock aria-hidden />
          {ta('waitingForApproval')}
        </Badge>
      )}
    </>
  )
  if (card) {
    return (
      <div className="flex min-w-52 items-start gap-3">
        <span
          aria-hidden
          className="grid size-10 shrink-0 place-items-center rounded-lg bg-primary/10 text-primary"
        >
          <SiteIcon type={site.type} className="size-5" />
        </span>
        <div className="grid min-w-0 gap-1">
          <span className="flex flex-wrap items-center gap-2 font-medium whitespace-normal">
            {site.name}
            {chips}
          </span>
          <span className="text-xs text-muted-foreground tabular-nums">{site.siteCode}</span>
          {place && (
            <span className="flex max-w-md items-start gap-1.5 text-xs whitespace-normal text-muted-foreground">
              <MapPin aria-hidden className="mt-px size-3.5 shrink-0" />
              {place}
            </span>
          )}
        </div>
      </div>
    )
  }
  return (
    <div className="grid min-w-56 gap-0.5">
      <span className="text-xs text-muted-foreground tabular-nums">{site.siteCode}</span>
      <span className="flex flex-wrap items-center gap-2 font-medium">
        {site.name}
        {chips}
      </span>
      <span className="max-w-md truncate text-xs text-muted-foreground">{place}</span>
    </div>
  )
}

export function SiteTable<T extends SiteRow>({
  rows,
  loading,
  error,
  emptyText,
  extraColumns = [],
  actions,
  waiting,
  cards,
}: {
  rows: T[] | undefined
  loading: boolean
  error: boolean
  emptyText: string
  extraColumns?: { header: string; cell: (site: T) => ReactNode }[]
  actions?: (site: T) => ReactNode
  /** Sites with a change waiting for Super Admin approval. */
  waiting?: ReadonlySet<string>
  /** Each site as its own card, the Measure list (ADR 0032). */
  cards?: boolean
}) {
  const t = useTranslations('sites.columns')
  const tc = useTranslations('app.common')
  const columns = 1 + extraColumns.length + (actions ? 1 : 0)
  return (
    <div className={cn('overflow-x-auto', !cards && 'rounded-xl border bg-card')}>
      {/* Cards are table rows drawn apart, so the columns still line up and read as a table;
          skeleton and message rows take the card too, near a real one's height. */}
      <Table
        className={cn(
          cards &&
            'border-separate border-spacing-y-2 [&_tbody>tr]:border-0 [&_tbody>tr>td]:h-28 [&_tbody>tr>td]:border-y [&_tbody>tr>td]:bg-card [&_tbody>tr>td]:px-3 [&_tbody>tr>td]:py-4 [&_tbody>tr>td:first-child]:rounded-l-xl [&_tbody>tr>td:first-child]:border-l [&_tbody>tr>td:first-child]:pl-4 [&_tbody>tr>td:last-child]:rounded-r-xl [&_tbody>tr>td:last-child]:border-r [&_tbody>tr>td:last-child]:pr-4',
        )}
      >
        <TableHeader className={cn(cards && '[&_tr]:border-0')}>
          <TableRow
            className={cn(
              cards
                ? 'hover:bg-transparent [&>th]:px-3 [&>th:first-child]:pl-4'
                : 'bg-muted/50 hover:bg-muted/50',
            )}
          >
            <TableHead>{t('site')}</TableHead>
            {extraColumns.map((column) => (
              <TableHead key={column.header}>{column.header}</TableHead>
            ))}
            {actions && <TableHead className="w-32 text-right">{t('actions')}</TableHead>}
          </TableRow>
        </TableHeader>
        <TableBody>
          {loading ? (
            <TableSkeleton columns={columns} />
          ) : error ? (
            <TableMessage columns={columns}>{tc('loadFailed')}</TableMessage>
          ) : !rows?.length ? (
            <TableMessage columns={columns}>{emptyText}</TableMessage>
          ) : (
            rows.map((site) => (
              <TableRow
                key={site.id}
                data-site={site.id}
                className={cn(
                  cards ? 'hover:bg-transparent' : site.status === 'locked' && 'bg-muted/30',
                )}
              >
                <TableCell>
                  <SiteCell site={site} waiting={waiting?.has(site.id)} card={cards} />
                </TableCell>
                {extraColumns.map((column) => (
                  <TableCell key={column.header}>{column.cell(site)}</TableCell>
                ))}
                {actions && <TableCell className="text-right">{actions(site)}</TableCell>}
              </TableRow>
            ))
          )}
        </TableBody>
      </Table>
    </div>
  )
}

export function IconAction({
  label,
  onClick,
  children,
  destructive,
  disabled,
}: {
  label: string
  onClick: () => void
  children: ReactNode
  destructive?: boolean
  disabled?: boolean
}) {
  return (
    <Tooltip>
      <TooltipTrigger
        render={
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label={label}
            onClick={onClick}
            disabled={disabled}
            className={destructive ? 'text-destructive hover:text-destructive' : undefined}
          />
        }
      >
        {children}
      </TooltipTrigger>
      <TooltipContent>{label}</TooltipContent>
    </Tooltip>
  )
}

export interface SiteRights {
  create: boolean
  edit: boolean
  delete: boolean
  /** Growlity's lock and unlock. */
  lock: boolean
}

/** The settings list: the count against the limit, create, edit, delete, and for staff lock
 * and unlock (sites.md, "Settings-mode list"). Writes always name the org, as today's dialogs
 * do, so a member who is also staff acts through the staff path. */
export function SitesPanel({
  rows,
  liveCount,
  siteLimit,
  loading,
  error,
  org,
  can,
  waiting,
}: {
  rows: SiteRow[] | undefined
  liveCount: number
  siteLimit: number | null
  loading: boolean
  error: boolean
  org: { id: string; code: string }
  can: SiteRights
  /** Sites with a change waiting for approval: delete, lock and unlock wait too (sites.md). */
  waiting?: ReadonlySet<string>
}) {
  const t = useTranslations('sites')
  const tc = useTranslations('app.common')
  const search = useSiteSearch(rows)
  const [creating, setCreating] = useState(false)
  const [editing, setEditing] = useState<SiteRow | null>(null)
  const [deleting, setDeleting] = useState<SiteRow | null>(null)
  const [locking, setLocking] = useState<SiteRow | null>(null)
  const panel = useRef<HTMLElement>(null)
  const createButton = useRef<HTMLButtonElement>(null)
  const atLimit = atSiteLimit(liveCount, siteLimit)

  const actions = (site: SiteRow) => {
    if (site.status === 'locked' && !can.lock) {
      return <span className="text-xs text-muted-foreground">{t('contactToUnlock')}</span>
    }
    return (
      <div className="flex justify-end gap-0.5">
        {can.edit && site.status !== 'locked' && (
          <IconAction label={tc('edit')} onClick={() => setEditing(site)}>
            <Pencil />
          </IconAction>
        )}
        {can.lock && (
          <IconAction
            label={site.status === 'locked' ? t('lock.unlock') : t('lock.lock')}
            onClick={() => setLocking(site)}
            disabled={waiting?.has(site.id)}
          >
            <SwapIcon showOn={site.status === 'locked'} on={<LockOpen />} off={<Lock />} />
          </IconAction>
        )}
        {can.delete && (
          <IconAction
            label={tc('delete')}
            onClick={() => setDeleting(site)}
            destructive
            disabled={waiting?.has(site.id)}
          >
            <Trash2 />
          </IconAction>
        )}
      </div>
    )
  }

  const anyAction = can.edit || can.delete || can.lock || rows?.some((s) => s.status === 'locked')

  return (
    <section ref={panel} className="grid gap-4">
      <div className="flex flex-wrap items-center gap-3">
        <Badge
          variant={atLimit ? 'destructive' : 'secondary'}
          className="h-7 px-3 text-sm font-normal tabular-nums"
        >
          {siteLimit === null
            ? t('countUnlimited', { live: liveCount })
            : t('count', { live: liveCount, limit: siteLimit })}
        </Badge>
        <div className="flex-1" />
        {search.searchable && <SiteSearch value={search.query} onChange={search.setQuery} />}
        {can.create && (
          <Button
            ref={createButton}
            onClick={() => (atLimit ? toast.error(t('upgrade')) : setCreating(true))}
          >
            {atLimit ? <Lock data-icon="inline-start" /> : <Plus data-icon="inline-start" />}
            {t('create')}
          </Button>
        )}
      </div>
      <SiteTable
        rows={search.rows}
        loading={loading}
        error={error}
        emptyText={t('emptySettings')}
        actions={anyAction ? actions : undefined}
        waiting={waiting}
      />
      {can.create && (
        <SiteDialog
          open={creating}
          onOpenChange={setCreating}
          orgId={org.id}
          onDone={() => pulse(createButton.current)}
        />
      )}
      {can.edit && (
        <SiteDialog
          open={editing !== null}
          onOpenChange={(open) => !open && setEditing(null)}
          site={editing ?? undefined}
          orgId={org.id}
          onDone={() =>
            pulse(editing && panel.current?.querySelector(`[data-site="${editing.id}"]`))
          }
        />
      )}
      {can.delete && (
        <DeleteSiteDialog
          site={deleting}
          orgId={org.id}
          orgCode={org.code}
          onClose={() => setDeleting(null)}
        />
      )}
      {can.lock && (
        <LockSiteDialog site={locking} orgId={org.id} onClose={() => setLocking(null)} />
      )}
    </section>
  )
}

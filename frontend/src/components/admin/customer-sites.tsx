import { Lock, LockOpen, MapPin, MoreHorizontal, Pencil, Plus, Trash2 } from 'lucide-react'
import { useRef, useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { useApprovalsWaitingChanges } from '@/api/generated/approvals/approvals'
import type { SiteRow } from '@/api/generated/model'
import { useSitesOfOrg } from '@/api/generated/sites/sites'
import { EmptyState } from '@/components/admin/empty-state'
import { WaitingBadge } from '@/components/admin/org-badges'
import { PageSection } from '@/components/admin/page-section'
import { SearchField } from '@/components/admin/search-field'
import { DeleteSiteDialog, LockSiteDialog } from '@/components/sites/site-actions'
import { SiteDialog } from '@/components/sites/site-dialog'
import { TableMessage, TableSkeleton } from '@/components/table-states'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { useCountryName } from '@/lib/geo'
import { pulse } from '@/lib/motion'
import { useSession } from '@/lib/session'
import { atSiteLimit, useSiteSearch, useSiteTypeLabel } from '@/lib/sites'

/** Locked, and waiting for approval: what a site's name carries in every staff list. */
export function SiteChips({ site, waiting }: { site: SiteRow; waiting?: boolean }) {
  const t = useTranslations('sites')
  return (
    <>
      {site.status === 'locked' && (
        <Badge variant="outline" className="font-normal">
          <Lock aria-hidden />
          {t('locked')}
        </Badge>
      )}
      {waiting && <WaitingBadge />}
    </>
  )
}

/** An organization's sites for staff, locked ones included, against its limit: create, edit,
 * lock, unlock and delete (sites.md, "Settings-mode list"). Lock and unlock need
 * `organizations.update`; without it a locked site says who unlocks it instead of any action. A site with a change waiting can't be changed again until then. */
export function CustomerSites({ orgId }: { orgId: string }) {
  const t = useTranslations('sites')
  const ta = useTranslations('admin.customer')
  const tc = useTranslations('app.common')
  const grants = useSession().staff?.grants ?? []
  const can = {
    create: grants.includes('organizations.create'),
    edit: grants.includes('organizations.update'),
    delete: grants.includes('organizations.delete'),
  }
  const sites = useSitesOfOrg(orgId)
  const waitingChanges = useApprovalsWaitingChanges({ targetType: 'sites' })
  const waiting = new Set(waitingChanges.data?.targetIds ?? [])
  const typeLabel = useSiteTypeLabel()
  const countryName = useCountryName()
  const search = useSiteSearch(sites.data?.items)
  const [creating, setCreating] = useState(false)
  const [editing, setEditing] = useState<SiteRow | null>(null)
  const [deleting, setDeleting] = useState<SiteRow | null>(null)
  const [locking, setLocking] = useState<SiteRow | null>(null)
  const table = useRef<HTMLDivElement>(null)
  const createButton = useRef<HTMLButtonElement>(null)
  const live = sites.data?.liveCount ?? 0
  const limit = sites.data?.siteLimit ?? null
  const full = atSiteLimit(live, limit)

  const create = can.create && (
    <Button
      ref={createButton}
      onClick={() => (full ? toast.error(t('upgrade')) : setCreating(true))}
    >
      {full ? <Lock data-icon="inline-start" /> : <Plus data-icon="inline-start" />}
      {t('create')}
    </Button>
  )
  const mayAct = can.edit || can.delete
  const anyAction = mayAct || !!sites.data?.items.some(({ status }) => status === 'locked')
  const columns = anyAction ? 5 : 4

  return (
    <PageSection
      title={ta('sections.sites')}
      badge={
        sites.data && (
          <Badge variant={full ? 'destructive' : 'secondary'} className="font-normal tabular-nums">
            {limit === null ? t('countUnlimited', { live }) : t('count', { live, limit })}
          </Badge>
        )
      }
      actions={
        <>
          {search.searchable && (
            <SearchField
              label={t('searchLabel')}
              placeholder={t('search')}
              value={search.query}
              onChange={search.setQuery}
            />
          )}
          {create}
        </>
      }
    >
      <div ref={table} className="overflow-x-auto rounded-xl border bg-card">
        <Table className="min-w-[48rem]">
          <TableHeader>
            <TableRow className="bg-muted/50 hover:bg-muted/50">
              <TableHead>{t('columns.site')}</TableHead>
              <TableHead>{t('form.siteCode')}</TableHead>
              <TableHead>{t('form.type')}</TableHead>
              <TableHead>{t('form.address')}</TableHead>
              {anyAction && (
                <TableHead className="w-12">
                  <span className="sr-only">{tc('actions')}</span>
                </TableHead>
              )}
            </TableRow>
          </TableHeader>
          <TableBody>
            {sites.isPending ? (
              <TableSkeleton columns={columns} />
            ) : sites.isError ? (
              <TableMessage columns={columns}>{tc('loadFailed')}</TableMessage>
            ) : !search.rows?.length ? (
              <TableMessage columns={columns}>
                {search.query ? (
                  ta('sites.emptySearch')
                ) : (
                  <EmptyState icon={MapPin} title={ta('sites.empty')} />
                )}
              </TableMessage>
            ) : (
              search.rows.map((site) => {
                const held = waiting.has(site.id)
                const locked = site.status === 'locked'
                return (
                  <TableRow key={site.id} data-site={site.id}>
                    <TableCell className="max-w-80 whitespace-normal">
                      <span className="flex flex-wrap items-center gap-x-2 gap-y-1">
                        <span className="font-medium [overflow-wrap:anywhere]">{site.name}</span>
                        <SiteChips site={site} waiting={held} />
                      </span>
                    </TableCell>
                    <TableCell>{site.siteCode}</TableCell>
                    <TableCell>{site.type && typeLabel(site.type)}</TableCell>
                    <TableCell className="max-w-80 whitespace-normal text-muted-foreground">
                      {[site.address, site.city, site.country && countryName(site.country)]
                        .filter(Boolean)
                        .join(', ')}
                    </TableCell>
                    {anyAction && (
                      <TableCell className="text-right">
                        {locked && !can.edit ? (
                          <span className="inline-flex min-h-8 items-center text-xs text-muted-foreground">
                            {t('contactToUnlock')}
                          </span>
                        ) : (
                          mayAct && (
                            <DropdownMenu>
                              <DropdownMenuTrigger
                                render={<Button variant="ghost" size="icon" />}
                                aria-label={ta('actionsFor', { name: site.name })}
                              >
                                <MoreHorizontal />
                              </DropdownMenuTrigger>
                              <DropdownMenuContent align="end" className="w-44">
                                {can.edit && !locked && (
                                  <DropdownMenuItem onClick={() => setEditing(site)}>
                                    <Pencil />
                                    {tc('edit')}
                                  </DropdownMenuItem>
                                )}
                                {can.edit && (
                                  <DropdownMenuItem
                                    disabled={held}
                                    onClick={() => setLocking(site)}
                                  >
                                    {locked ? <LockOpen /> : <Lock />}
                                    {locked ? t('lock.unlock') : t('lock.lock')}
                                  </DropdownMenuItem>
                                )}
                                {can.delete && (
                                  <DropdownMenuItem
                                    variant="destructive"
                                    disabled={held}
                                    onClick={() => setDeleting(site)}
                                  >
                                    <Trash2 />
                                    {tc('delete')}
                                  </DropdownMenuItem>
                                )}
                              </DropdownMenuContent>
                            </DropdownMenu>
                          )
                        )}
                      </TableCell>
                    )}
                  </TableRow>
                )
              })
            )}
          </TableBody>
        </Table>
      </div>
      {can.create && (
        <SiteDialog
          open={creating}
          onOpenChange={setCreating}
          orgId={orgId}
          onDone={() => pulse(createButton.current)}
        />
      )}
      {can.edit && (
        <>
          <SiteDialog
            open={editing !== null}
            onOpenChange={(open) => !open && setEditing(null)}
            site={editing ?? undefined}
            orgId={orgId}
            onDone={() =>
              pulse(editing && table.current?.querySelector(`[data-site="${editing.id}"]`))
            }
          />
          <LockSiteDialog site={locking} orgId={orgId} onClose={() => setLocking(null)} />
        </>
      )}
      {can.delete && (
        <DeleteSiteDialog
          site={deleting}
          orgId={orgId}
          orgCode={sites.data?.orgCode ?? ''}
          onClose={() => setDeleting(null)}
        />
      )}
    </PageSection>
  )
}

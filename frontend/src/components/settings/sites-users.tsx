import { useQueryClient } from '@tanstack/react-query'
import { Lock, MapPin, Pencil, Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { ApiError } from '@/api/fetcher'
import {
  getAccountsOrgUsersQueryOptions,
  useAccountsOrgUsers,
} from '@/api/generated/accounts/accounts'
import type { OrgUserRow, OrgUsersOut, SiteRow } from '@/api/generated/model'
import { useOrgUsersUpdate } from '@/api/generated/org-users/org-users'
import { useSitesList } from '@/api/generated/sites/sites'
import { ExpandingSearch } from '@/components/expanding-search'
import { CreateOrgUserDialog, OrgUserActions } from '@/components/org-users'
import { PersonAvatar } from '@/components/person-avatar'
import type { Option } from '@/components/simple-select'
import { DeleteSiteDialog } from '@/components/sites/site-actions'
import { SiteDialog } from '@/components/sites/site-dialog'
import { SiteIcon } from '@/components/sites/site-icon'
import { IconAction, SiteSearch } from '@/components/sites/site-table'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { StatusBadge } from '@/components/users'
import { canReadOrgAudit } from '@/lib/access'
import { errorMessage } from '@/lib/errors'
import { useCountryName } from '@/lib/geo'
import { useSession } from '@/lib/session'
import { atSiteLimit, useSiteSearch, useSiteTypeLabel } from '@/lib/sites'
import { useRefreshUsers } from '@/lib/users'
import { cn } from '@/lib/utils'

// Everyone at once: each site shows who is on it.
const EVERYONE = { pageSize: 'all' }
const MAX_FACES = 4

/** An org admin is on every site without being assigned to any (permissions.md). */
const isOn = (user: OrgUserRow, siteId: string) =>
  user.role === 'org_admin' || user.sites.some((site) => site.id === siteId)

/** Settings > Sites & Users: the sites as cards, and the chosen one's people under them
 * (ADR 0035). Everyone sees the sites; the people are for org admins and owners. */
export function SitesUsers() {
  const t = useTranslations('sites')
  const tc = useTranslations('app.common')
  const session = useSession()
  const seesUsers = canReadOrgAudit(session.user.role)
  const sites = useSitesList({ include_locked: true })
  const users = useAccountsOrgUsers(EVERYONE, { query: { enabled: seesUsers } })
  const search = useSiteSearch(sites.data?.items)
  const [siteId, setSiteId] = useState<string | null>(null)
  const [creating, setCreating] = useState(false)

  const canEdit = sites.data?.canEdit ?? false
  const live = sites.data?.liveCount ?? 0
  const limit = sites.data?.siteLimit ?? null
  const atLimit = atSiteLimit(live, limit)
  const shown = search.rows ?? []
  // A search or a delete can take the chosen site away; the first one left stands in.
  const site = shown.find((row) => row.id === siteId) ?? shown.at(0)
  const orgId = session.org?.id ?? ''

  return (
    <div className="grid gap-6">
      <section className="grid gap-3" aria-label={t('title')}>
        <div className="flex flex-wrap items-center gap-3">
          <CountBadge full={atLimit}>
            {limit === null ? t('countUnlimited', { live }) : t('count', { live, limit })}
          </CountBadge>
          <div className="flex-1" />
          {search.searchable && <SiteSearch value={search.query} onChange={search.setQuery} />}
          {canEdit && (
            <Button
              variant="outline"
              onClick={() => (atLimit ? toast.error(t('upgrade')) : setCreating(true))}
            >
              {atLimit ? <Lock data-icon="inline-start" /> : <Plus data-icon="inline-start" />}
              {t('create')}
            </Button>
          )}
        </div>
        {sites.isPending ? (
          <CardSkeletons />
        ) : sites.isError ? (
          <p className="text-destructive">{tc('loadFailed')}</p>
        ) : !shown.length ? (
          <p className="rounded-xl border py-10 text-center text-muted-foreground">
            {t('emptySettings')}
          </p>
        ) : (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {shown.map((row) => (
              <SiteCard
                key={row.id}
                site={row}
                people={users.data?.items.filter((user) => isOn(user, row.id)) ?? []}
                chosen={row.id === site?.id}
                onChoose={() => setSiteId(row.id)}
              />
            ))}
          </div>
        )}
      </section>
      {site && (
        <section className="grid gap-4" aria-label={site.name}>
          <SiteHeading site={site} canEdit={canEdit} orgId={orgId} />
          {seesUsers && (
            <People
              site={site}
              sites={(sites.data?.items ?? []).map(({ id, name }) => ({ value: id, label: name }))}
              users={users.data}
              failed={users.isError}
            />
          )}
        </section>
      )}
      {canEdit && <SiteDialog open={creating} onOpenChange={setCreating} orgId={orgId} />}
    </div>
  )
}

function CountBadge({ full, children }: { full: boolean; children: string }) {
  return (
    <Badge
      variant={full ? 'destructive' : 'secondary'}
      className="h-7 px-3 text-sm font-normal tabular-nums"
    >
      {children}
    </Badge>
  )
}

function CardSkeletons() {
  return (
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3" aria-hidden>
      {Array.from({ length: 3 }, (_, i) => (
        <Skeleton key={i} className="h-27 rounded-xl" />
      ))}
    </div>
  )
}

function SiteCard({
  site,
  people,
  chosen,
  onChoose,
}: {
  site: SiteRow
  people: OrgUserRow[]
  chosen: boolean
  onChoose: () => void
}) {
  const t = useTranslations('sites')
  const typeLabel = useSiteTypeLabel()
  const more = people.length - MAX_FACES
  return (
    <button
      type="button"
      aria-pressed={chosen}
      onClick={onChoose}
      className="grid min-h-27 content-between gap-3 rounded-xl border bg-card p-4 text-left transition-colors outline-none hover:border-foreground/25 focus-visible:ring-3 focus-visible:ring-ring/50 aria-pressed:border-primary aria-pressed:bg-primary/5 aria-pressed:ring-1 aria-pressed:ring-primary"
    >
      <span className="flex h-6 items-center justify-between gap-2">
        <SiteIcon
          type={site.type}
          className={cn('size-5', chosen ? 'text-primary' : 'text-muted-foreground')}
        />
        <span className="flex items-center -space-x-1" aria-hidden>
          {people.slice(0, MAX_FACES).map((user) => (
            <PersonAvatar key={user.id} name={user.name} size="sm" className="ring-2 ring-card" />
          ))}
          {more > 0 && (
            <span className="pl-3 text-xs text-muted-foreground tabular-nums">+{more}</span>
          )}
        </span>
      </span>
      <span className="grid gap-0.5">
        <span className="font-medium text-pretty">{site.name}</span>
        <span className="flex items-center gap-1.5 text-xs text-muted-foreground">
          {typeLabel(site.type)}
          {site.status === 'locked' && (
            <Badge variant="outline" className="gap-1 font-normal">
              <Lock aria-hidden />
              {t('locked')}
            </Badge>
          )}
        </span>
      </span>
    </button>
  )
}

function SiteHeading({ site, canEdit, orgId }: { site: SiteRow; canEdit: boolean; orgId: string }) {
  const t = useTranslations('sites')
  const tc = useTranslations('app.common')
  const orgCode = useSession().org?.orgCode ?? ''
  const countryName = useCountryName()
  const [editing, setEditing] = useState(false)
  const [deleting, setDeleting] = useState(false)
  // The list can move on to another site while a dialog is open, as it does after a delete; the
  // dialog keeps the site it was opened for.
  const [held, setHeld] = useState(site)
  const place = [site.address, site.city, site.country && countryName(site.country)]
    .filter(Boolean)
    .join(', ')
  return (
    <div className="flex items-start justify-between gap-3 border-t pt-5">
      <div className="grid min-w-0 gap-1">
        <h3 className="flex flex-wrap items-baseline gap-x-2 text-base font-medium">
          {site.name}
          <span className="text-xs font-normal text-muted-foreground tabular-nums">
            {site.siteCode}
          </span>
        </h3>
        {place && (
          <span className="flex items-start gap-1.5 text-xs text-muted-foreground">
            <MapPin aria-hidden className="mt-px size-3.5 shrink-0" />
            {place}
          </span>
        )}
      </div>
      {site.status === 'locked' ? (
        <span className="text-xs text-muted-foreground">{t('contactToUnlock')}</span>
      ) : (
        canEdit && (
          <div className="flex shrink-0 gap-0.5">
            <IconAction
              label={t('form.editTitle')}
              onClick={() => {
                setHeld(site)
                setEditing(true)
              }}
            >
              <Pencil />
            </IconAction>
            <IconAction
              label={`${tc('delete')}: ${site.name}`}
              onClick={() => {
                setHeld(site)
                setDeleting(true)
              }}
              destructive
            >
              <Trash2 />
            </IconAction>
          </div>
        )
      )}
      <SiteDialog open={editing} onOpenChange={setEditing} site={held} orgId={orgId} />
      <DeleteSiteDialog
        site={deleting ? held : null}
        orgId={orgId}
        orgCode={orgCode}
        onClose={() => setDeleting(false)}
      />
    </div>
  )
}

function People({
  site,
  sites,
  users,
  failed,
}: {
  site: SiteRow
  sites: Option[]
  users: OrgUsersOut | undefined
  failed: boolean
}) {
  const t = useTranslations('app')
  const canManage = useSession().user.role === 'org_admin'
  const queryClient = useQueryClient()
  const update = useOrgUsersUpdate()
  const refresh = useRefreshUsers()
  const [query, setQuery] = useState('')
  const [creating, setCreating] = useState(false)
  // One change at a time: a save replaces the person's whole site list.
  const [busy, setBusy] = useState<string | null>(null)

  const limit = users?.userLimit ?? null
  const count = users?.usersCount ?? 0
  const atLimit = limit !== null && count >= limit
  const needle = query.trim().toLowerCase()
  const rows = users?.items.filter(
    ({ name, email }) =>
      name.toLowerCase().includes(needle) || email.toLowerCase().includes(needle),
  )

  const toggle = async (id: string, add: boolean) => {
    setBusy(id)
    try {
      // The list may be stale, so the change is made to what the server holds now.
      const { items } = await queryClient.query({
        ...getAccountsOrgUsersQueryOptions(EVERYONE),
        staleTime: 0,
      })
      const user = items.find((row) => row.id === id)
      if (!user) return
      const others = user.sites.map((row) => row.id).filter((row) => row !== site.id)
      await update.mutateAsync({
        data: { id, isActive: user.isActive, siteIds: add ? [...others, site.id] : others },
      })
      toast.success(t('users.updated'))
      await refresh()
    } catch (error) {
      // The last site can't go; the server names the rule on the field.
      const rule = error instanceof ApiError ? error.fieldErrors.siteIds : undefined
      toast.error(rule ?? errorMessage(error, t('common.somethingWrong')))
    } finally {
      setBusy(null)
    }
  }

  return (
    <>
      <div className="flex flex-wrap items-center gap-3">
        <h4 className="font-medium">{t('users.title')}</h4>
        <CountBadge full={atLimit}>
          {t('users.count', { total: count, limit: limit ?? t('common.unlimited') })}
        </CountBadge>
        <div className="flex-1" />
        <ExpandingSearch
          label={t('users.searchLabel')}
          placeholder={t('common.search')}
          value={query}
          onChange={setQuery}
        />
        {canManage && (
          <Button onClick={() => (atLimit ? toast.error(t('users.upgrade')) : setCreating(true))}>
            {atLimit ? <Lock data-icon="inline-start" /> : <Plus data-icon="inline-start" />}
            {t('users.create')}
          </Button>
        )}
      </div>
      {!rows && !failed ? (
        <div className="grid gap-2 lg:grid-cols-2" aria-hidden>
          {Array.from({ length: 4 }, (_, i) => (
            <Skeleton key={i} className="h-16 rounded-xl" />
          ))}
        </div>
      ) : !rows ? (
        <p className="text-destructive">{t('common.loadFailed')}</p>
      ) : !rows.length ? (
        <p className="rounded-xl border py-10 text-center text-muted-foreground">
          {t('users.empty')}
        </p>
      ) : (
        <ul className="grid gap-2 lg:grid-cols-2">
          {rows.map((user) => {
            const on = isOn(user, site.id)
            const label = on ? t('common.remove') : t('common.add')
            return (
              <li
                key={user.id}
                className={cn(
                  'flex min-w-0 items-center gap-3 rounded-xl border px-3 py-2.5',
                  on ? 'bg-card' : 'border-dashed',
                )}
              >
                <PersonAvatar name={user.name || user.email} className={cn(!on && 'opacity-60')} />
                <div className="grid min-w-0 flex-1 leading-snug">
                  <span className="flex min-w-0 items-center gap-2">
                    <span className={cn('truncate', on ? 'font-medium' : 'text-muted-foreground')}>
                      {user.name}
                    </span>
                    <StatusBadge row={user} />
                  </span>
                  <span className="truncate text-xs text-muted-foreground">{user.email}</span>
                  <span className="truncate text-xs text-muted-foreground">
                    {t(`roles.${user.role}` as 'roles.user')}
                    {user.role === 'org_admin' && `, ${t('users.allSites')}`}
                  </span>
                </div>
                {canManage && user.role !== 'org_admin' && (
                  <div className="flex shrink-0 items-center gap-0.5">
                    <Button
                      variant="outline"
                      aria-label={`${label}: ${user.name}`}
                      disabled={busy !== null}
                      pending={busy === user.id}
                      onClick={() => void toggle(user.id, !on)}
                    >
                      {label}
                    </Button>
                    <OrgUserActions row={user} sites={sites} />
                  </div>
                )}
              </li>
            )
          })}
        </ul>
      )}
      {canManage && (
        <CreateOrgUserDialog
          key={site.id}
          open={creating}
          onOpenChange={setCreating}
          sites={sites}
          siteId={site.id}
        />
      )}
    </>
  )
}

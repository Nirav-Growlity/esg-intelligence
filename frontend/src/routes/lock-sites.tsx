import { useQueryClient } from '@tanstack/react-query'
import { createFileRoute, useNavigate } from '@tanstack/react-router'
import { Loader2, Lock } from 'lucide-react'
import { useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { useSitesList, useSitesLock } from '@/api/generated/sites/sites'
import { GateLayout } from '@/components/gate-layout'
import {
  AlertDialog,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import { Skeleton } from '@/components/ui/skeleton'
import { ORG_HOME } from '@/lib/access'
import { isHeld } from '@/lib/approvals/held'
import { errorMessage } from '@/lib/errors'
import { useCountryName } from '@/lib/geo'
import { requireSiteGate, useSession } from '@/lib/session'
import { cn } from '@/lib/utils'

/** An org over its site limit stops here until its org admin locks the extra sites
 * (sites.md, `/lock-sites`). */
export const Route = createFileRoute('/lock-sites')({
  beforeLoad: ({ context }) => requireSiteGate(context.queryClient, 'lock_sites'),
  component: LockSitesPage,
})

function LockSitesPage() {
  const t = useTranslations('sites.lockSites')
  const tc = useTranslations('app.common')
  const tl = useTranslations('sites.lock')
  const session = useSession()
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const countryName = useCountryName()
  const list = useSitesList()
  const lock = useSitesLock()
  const [chosen, setChosen] = useState<string[]>([])
  const [confirming, setConfirming] = useState(false)

  const sites = [...(list.data?.items ?? [])].sort((a, b) => a.name.localeCompare(b.name))
  const live = list.data?.liveCount ?? 0
  const limit = list.data?.siteLimit ?? 0
  const needed = Math.max(live - limit, 0)
  const ready = needed > 0 && chosen.length === needed

  const toggle = (id: string, on: boolean) =>
    setChosen((current) => (on ? [...current, id] : current.filter((c) => c !== id)))

  const confirm = async () => {
    try {
      // The org admin's own lock is never held, but the route's type allows a 202.
      const saved = await lock.mutateAsync({ data: { siteIds: chosen } })
      toast.success(isHeld(saved) ? saved.detail : tl('locked', { count: saved.result.locked }))
      await queryClient.invalidateQueries()
      await navigate({ to: ORG_HOME })
    } catch (error) {
      toast.error(errorMessage(error, t('failed')))
      setConfirming(false)
    }
  }

  return (
    <GateLayout>
      <div className="grid gap-6">
        <div className="grid gap-2">
          <h1 className="text-2xl font-semibold tracking-[-0.02em]">{t('title')}</h1>
          {list.data && (
            <p className="text-muted-foreground">
              {t('body', {
                company: session.org?.companyName ?? '',
                live,
                limit,
                count: needed,
              })}
            </p>
          )}
        </div>
        <div className="rounded-[14px] border bg-card">
          <div className="flex items-center justify-between border-b px-4 py-3 text-sm">
            <span aria-live="polite" className="font-medium tabular-nums">
              {t('selected', { selected: chosen.length, count: needed })}
            </span>
          </div>
          <ul className="divide-y">
            {list.isPending
              ? Array.from({ length: 4 }, (_, i) => (
                  <li key={i} className="px-4 py-3">
                    <Skeleton className="h-9 w-full" />
                  </li>
                ))
              : sites.map((site) => {
                  const checked = chosen.includes(site.id)
                  const disabled = !checked && chosen.length >= needed
                  return (
                    <li key={site.id}>
                      <label
                        className={cn(
                          'flex cursor-pointer items-center gap-3 px-4 py-3 transition-colors hover:bg-muted/40',
                          checked && 'bg-primary/5',
                          disabled && 'cursor-not-allowed opacity-50 hover:bg-transparent',
                        )}
                      >
                        <Checkbox
                          checked={checked}
                          disabled={disabled}
                          onCheckedChange={(on) => toggle(site.id, on)}
                        />
                        <span className="grid min-w-0 flex-1 gap-0.5">
                          <span className="truncate font-medium">{site.name}</span>
                          <span className="truncate text-xs text-muted-foreground">
                            {site.siteCode} ·{' '}
                            {[site.city, countryName(site.country)].filter(Boolean).join(', ')}
                          </span>
                        </span>
                        {checked && <Lock className="size-4 text-primary" aria-hidden />}
                      </label>
                    </li>
                  )
                })}
          </ul>
        </div>
        <Button className="w-fit" disabled={!ready} onClick={() => setConfirming(true)}>
          <Lock data-icon="inline-start" />
          {t('submit', { count: needed })}
        </Button>
      </div>
      <AlertDialog
        open={confirming}
        onOpenChange={(open) => !lock.isPending && setConfirming(open)}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{t('confirmTitle')}</AlertDialogTitle>
            <AlertDialogDescription>{t('confirmBody')}</AlertDialogDescription>
          </AlertDialogHeader>
          <ul className="grid gap-1 text-sm">
            {sites
              .filter((site) => chosen.includes(site.id))
              .map((site) => (
                <li key={site.id} className="flex items-center gap-2">
                  <Lock className="size-3.5 text-muted-foreground" aria-hidden />
                  {site.name}
                </li>
              ))}
          </ul>
          <AlertDialogFooter>
            <Button
              variant="outline"
              disabled={lock.isPending}
              onClick={() => setConfirming(false)}
            >
              {tc('cancel')}
            </Button>
            <Button disabled={lock.isPending} onClick={() => void confirm()}>
              {lock.isPending && <Loader2 className="animate-spin" data-icon="inline-start" />}
              {lock.isPending ? t('locking') : t('confirm')}
            </Button>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </GateLayout>
  )
}

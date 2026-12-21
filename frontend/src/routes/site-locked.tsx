import { createFileRoute } from '@tanstack/react-router'
import { Lock, Mail, RefreshCw } from 'lucide-react'
import { useTranslations } from 'use-intl'

import { useSitesAccess } from '@/api/generated/sites/sites'
import { GateLayout } from '@/components/gate-layout'
import { Button, buttonVariants } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { requireSiteGate, useSession } from '@/lib/session'

/** A client whose sites are all locked, or whose org is over its limit while the org admin
 * hasn't locked yet (sites.md, `/site-locked`). */
export const Route = createFileRoute('/site-locked')({
  beforeLoad: ({ context }) => requireSiteGate(context.queryClient, 'site_locked'),
  component: SiteLockedPage,
})

function SiteLockedPage() {
  const t = useTranslations('sites.siteLocked')
  const tg = useTranslations('sites.gate')
  const session = useSession()
  const access = useSitesAccess()
  const pending = access.data?.lockPending ?? false
  const admin = access.data?.orgAdmin ?? null
  const who = session.user.name || session.user.email
  const company = session.org?.companyName

  return (
    <GateLayout>
      {access.isPending ? (
        <div className="grid gap-8">
          <div className="grid gap-4">
            <Skeleton className="size-12 rounded-full" />
            <Skeleton className="h-8 w-2/3" />
            <Skeleton className="h-6 w-full" />
            <Skeleton className="h-5 w-1/2" />
          </div>
          <Skeleton className="h-8 w-32" />
        </div>
      ) : (
        <div className="grid animate-reveal gap-8">
          <div className="grid gap-4">
            <span className="flex size-12 items-center justify-center rounded-full bg-muted text-muted-foreground">
              <Lock className="size-5" aria-hidden />
            </span>
            <h1 className="text-2xl font-medium tracking-[-0.02em]">
              {pending ? t('pendingTitle') : t('lockedTitle')}
            </h1>
            <p className="text-muted-foreground">{pending ? t('pendingBody') : t('lockedBody')}</p>
            <p className="text-sm text-muted-foreground">
              {company ? tg('signedInAt', { name: who, company }) : tg('signedInAs', { name: who })}
            </p>
          </div>
          {admin && (
            <div className="grid gap-3 rounded-xl border bg-card p-4 sm:flex sm:items-center sm:justify-between">
              <div className="grid gap-0.5">
                <span className="text-xs text-muted-foreground">{tg('orgAdmin')}</span>
                <span className="font-medium">{admin.name}</span>
                <span className="text-sm text-muted-foreground">{admin.email}</span>
              </div>
              <a
                href={`mailto:${admin.email}?subject=${encodeURIComponent(
                  pending ? t('pendingSubject') : t('lockedSubject'),
                )}`}
                className={buttonVariants({ variant: 'outline', className: 'w-fit' })}
              >
                <Mail data-icon="inline-start" />
                {tg('emailAdmin')}
              </a>
            </div>
          )}
          <Button className="w-fit" onClick={() => window.location.assign('/')}>
            <RefreshCw data-icon="inline-start" />
            {t('checkAgain')}
          </Button>
        </div>
      )}
    </GateLayout>
  )
}

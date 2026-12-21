import { createFileRoute } from '@tanstack/react-router'
import { Copy, Mail, MapPinOff, RefreshCw } from 'lucide-react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { useSitesAccess } from '@/api/generated/sites/sites'
import { GateLayout } from '@/components/gate-layout'
import { Button, buttonVariants } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { requireSiteGate, useSession } from '@/lib/session'

const SUPPORT_EMAIL = 'contact@growlity.com'

/** A client with no live or locked site assigned (accounts.md, `/no-assign`). */
export const Route = createFileRoute('/no-assign')({
  beforeLoad: ({ context }) => requireSiteGate(context.queryClient, 'no_assign'),
  component: NoAssignPage,
})

function NoAssignPage() {
  const t = useTranslations('sites.noAssign')
  const tg = useTranslations('sites.gate')
  const session = useSession()
  const access = useSitesAccess()
  const admin = access.data?.orgAdmin ?? null
  const contact = admin ?? { name: t('support'), email: SUPPORT_EMAIL }
  const who = admin ? 'admin' : 'support'

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(contact.email)
      toast.success(t('copied', { who }))
    } catch {
      // No clipboard (an insecure page or a refused permission): the address stays on screen.
    }
  }

  const refresh = () => {
    toast.info(t('checking'))
    // A short pause so the notice is seen before the page reloads, as today.
    window.setTimeout(() => window.location.assign('/'), 600)
  }

  return (
    <GateLayout>
      <div className="grid gap-8">
        <div className="grid gap-4">
          <span className="flex size-12 items-center justify-center rounded-full bg-muted text-muted-foreground">
            <MapPinOff className="size-5" aria-hidden />
          </span>
          <h1 className="text-2xl font-medium tracking-[-0.02em]">{t('title')}</h1>
          <p className="text-muted-foreground">{t('body')}</p>
          {session.org && (
            <p className="text-sm text-muted-foreground">
              {t('linkedTo', { company: session.org.companyName, code: session.org.orgCode })}
            </p>
          )}
        </div>
        {access.isPending ? (
          <div className="grid gap-3 rounded-xl border bg-card p-4 sm:flex sm:items-center sm:justify-between">
            <div className="grid gap-0.5">
              <Skeleton className="h-4 w-20" />
              <Skeleton className="h-6 w-40" />
              <Skeleton className="h-5 w-56" />
            </div>
            <div className="flex gap-2">
              <Skeleton className="size-8" />
              <Skeleton className="h-8 w-28" />
            </div>
          </div>
        ) : (
          <div className="grid animate-reveal gap-3 rounded-xl border bg-card p-4 sm:flex sm:items-center sm:justify-between">
            <div className="grid gap-0.5">
              {admin && <span className="text-xs text-muted-foreground">{tg('orgAdmin')}</span>}
              <span className="font-medium">{contact.name}</span>
              <span className="text-sm text-muted-foreground">{contact.email}</span>
            </div>
            <div className="flex gap-2">
              <Button
                variant="ghost"
                size="icon"
                aria-label={t('copy')}
                title={t('copy')}
                onClick={() => void copy()}
              >
                <Copy />
              </Button>
              <a
                href={`mailto:${contact.email}?subject=${encodeURIComponent(t('subject'))}`}
                className={buttonVariants({ variant: 'outline' })}
              >
                <Mail data-icon="inline-start" />
                {tg('emailAdmin')}
              </a>
            </div>
          </div>
        )}
        <Button className="w-fit" onClick={refresh}>
          <RefreshCw data-icon="inline-start" />
          {t('refresh')}
        </Button>
      </div>
    </GateLayout>
  )
}

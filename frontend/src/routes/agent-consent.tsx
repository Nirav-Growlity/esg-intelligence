import { createFileRoute, redirect } from '@tanstack/react-router'
import { Bot, Check } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useTranslations } from 'use-intl'

import { useAgentsConsent } from '@/api/generated/agents/agents'
import { csrfToken } from '@/api/fetcher'
import { AuthLayout } from '@/components/auth-layout'
import { Button } from '@/components/ui-sdk/button'
import { Skeleton } from '@/components/ui/skeleton'
import { loadSession } from '@/lib/session'

interface Search {
  request?: string
  error?: string
}

const text = (value: unknown) => (typeof value === 'string' && value ? value : undefined)

const ERRORS = new Set(['not_allowed', 'agents_off'])

/** The consent step of an outside agent's sign-in (ADR 0025). The server's authorize step
 * sends the browser here with a signed request. The agent's name and scopes come from the
 * server's reading of that request, never from the address, and the answer goes back to the
 * server as a plain form post. */
export const Route = createFileRoute('/agent-consent')({
  validateSearch: (search): Search => ({
    request: text(search.request),
    error: text(search.error),
  }),
  beforeLoad: async ({ context }) => {
    if (!(await loadSession(context.queryClient))) throw redirect({ to: '/login' })
  },
  component: AgentConsentPage,
})

function AgentConsentPage() {
  const { request, error } = Route.useSearch()
  if (error || !request) {
    return <Refused reason={!error ? 'missing' : ERRORS.has(error) ? error : 'not_allowed'} />
  }
  return <Consent request={request} />
}

function Refused({ reason }: { reason: string }) {
  const t = useTranslations('agents.consent')
  return (
    <AuthLayout title={t('refusedTitle')} footer={false}>
      <p role="alert" className="-mt-3 text-muted-foreground">
        {t(`errors.${reason}` as 'errors.missing')}
      </p>
    </AuthLayout>
  )
}

function Consent({ request }: { request: string }) {
  const t = useTranslations('agents.consent')
  const details = useAgentsConsent({ request })
  const [csrf, setCsrf] = useState('')

  useEffect(() => {
    void csrfToken().then(setCsrf)
  }, [])

  if (details.isError) return <Refused reason="missing" />
  if (!details.data) {
    return (
      <AuthLayout title={t('loading')} footer={false}>
        <div className="-mt-3 flex items-center gap-3">
          <Skeleton className="size-9 shrink-0 rounded-full" />
          <Skeleton className="h-5 w-48" />
        </div>
        <div className="grid gap-6">
          <div className="grid gap-3">
            {Array.from({ length: 3 }, (_, i) => (
              <div key={i} className="flex items-start gap-3">
                <Skeleton className="mt-0.5 size-4 shrink-0" />
                <Skeleton className="h-6 w-3/4" />
              </div>
            ))}
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Skeleton className="h-8" />
            <Skeleton className="h-8" />
          </div>
        </div>
      </AuthLayout>
    )
  }

  const { client, clientId, scopes } = details.data
  return (
    <AuthLayout title={t('title', { client })} footer={false}>
      <div className="-mt-3 flex animate-reveal items-center gap-3 text-sm text-muted-foreground">
        <span className="flex size-9 shrink-0 items-center justify-center rounded-full bg-accent text-accent-foreground">
          <Bot className="size-4" aria-hidden />
        </span>
        <span className="min-w-0 truncate" title={clientId}>
          {clientId}
        </span>
      </div>
      <form method="post" action="/identity/o/authorize" className="grid animate-reveal gap-6">
        <input type="hidden" name="csrfmiddlewaretoken" value={csrf} />
        <input type="hidden" name="request" value={request} />
        <ul className="grid gap-3">
          {scopes.map((scope) => (
            <li key={scope} className="flex items-start gap-3">
              <Check className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden />
              <span>
                {t.has(`scopes.${scope}`) ? t(`scopes.${scope}` as 'scopes.ghg:read') : scope}
              </span>
              <input type="hidden" name="scopes" value={scope} />
            </li>
          ))}
        </ul>
        <div className="grid grid-cols-2 gap-3">
          <Button type="submit" name="action" value="deny" variant="outline" disabled={!csrf}>
            {t('deny')}
          </Button>
          <Button type="submit" name="action" value="grant" disabled={!csrf}>
            {t('allow')}
          </Button>
        </div>
      </form>
    </AuthLayout>
  )
}

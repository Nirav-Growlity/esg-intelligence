import { createFileRoute, Link, Outlet, useRouterState } from '@tanstack/react-router'
import { Settings } from 'lucide-react'
import { useTranslations } from 'use-intl'

import { AppShell } from '@/components/app-shell'
import { buttonVariants } from '@/components/ui/button'
import { effectiveState, ORG_HOME, orgGate } from '@/lib/access'
import { featuresQuery, goTo, loadSession, useFeatures, useSession } from '@/lib/session'

/** The org panel: every page of a client organization. */
export const Route = createFileRoute('/_org')({
  beforeLoad: async ({ context, preload }) => {
    // The site gate can close at any time (a lowered limit, a locked site), so it is
    // checked against the server on every org page, as today's layout does; a hover
    // preload uses the cached session.
    const gate = orgGate(await loadSession(context.queryClient, { fresh: !preload }))
    if (gate !== 'ok') await goTo(gate, context.queryClient)
    await context.queryClient.query(featuresQuery)
  },
  component: OrgLayout,
})

function OrgLayout() {
  const session = useSession()
  const features = useFeatures()
  const t = useTranslations('sites')
  // Measure opens the site list; the Dashboard link joins the bar with the GHG dashboard (M7).
  return (
    <AppShell
      session={session}
      nav={[{ to: '/sites', label: t('measure') }]}
      homeHref={ORG_HOME}
      profileHref="/user/setting"
      showThemeToggle={effectiveState(features, 'theme_switch') === 'enabled'}
      actions={<SettingsLink />}
    >
      <Outlet />
    </AppShell>
  )
}

/** The gear at the right of the header, as in the current app. */
function SettingsLink() {
  const t = useTranslations('app.nav')
  const onSettings = useRouterState({
    select: (state) => state.location.pathname.startsWith('/setting'),
  })
  return (
    <Link
      to="/setting/$tab"
      params={{ tab: 'organization' }}
      aria-label={t('accountSettings')}
      title={t('accountSettings')}
      className={buttonVariants({
        variant: 'ghost',
        size: 'icon',
        className: onSettings ? 'text-primary' : undefined,
      })}
    >
      <Settings />
    </Link>
  )
}

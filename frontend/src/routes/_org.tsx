import { createFileRoute, Link, Outlet, useRouterState } from '@tanstack/react-router'
import { Settings } from 'lucide-react'
import { useTranslations } from 'use-intl'

import { AppShell } from '@/components/app-shell'
import { buttonVariants } from '@/components/ui/button'
import { effectiveState, ORG_HOME, orgGate } from '@/lib/access'
import { featuresQuery, goTo, loadSession, useFeatures, useSession } from '@/lib/session'

/** The org panel: every page of a client organization. */
export const Route = createFileRoute('/_org')({
  beforeLoad: async ({ context }) => {
    const gate = orgGate(await loadSession(context.queryClient))
    if (gate !== 'ok') await goTo(gate, context.queryClient)
    await context.queryClient.query(featuresQuery)
  },
  component: OrgLayout,
})

function OrgLayout() {
  const session = useSession()
  const features = useFeatures()
  // The GHG links (Dashboard, Measure) join the bar with the GHG milestones.
  return (
    <AppShell
      session={session}
      nav={[]}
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

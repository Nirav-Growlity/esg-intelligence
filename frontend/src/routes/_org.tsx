import { createFileRoute, Link, Outlet, useRouterState } from '@tanstack/react-router'
import { Lock, Settings } from 'lucide-react'
import { useTranslations } from 'use-intl'

import { AppShell } from '@/components/app-shell'
import { buttonVariants } from '@/components/ui/button'
import { effectiveState, orgGate, orgHome, showsGhgDashboard } from '@/lib/access'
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
  const td = useTranslations('dashboard')
  const ti = useTranslations('intensity')
  const tr = useTranslations('reports')
  const reports = effectiveState(features, 'reports')
  // Dashboard opens the GHG dashboard when the org has it; Measure opens the site list;
  // org admins also get Intensity Metrics, as today's top bar (UserLayout.tsx:470). Reports
  // closes the bar unless its key is hidden, locked ones with a lock (UserLayout.tsx:362, :571).
  const nav = [
    ...(showsGhgDashboard(features) ? [{ to: '/ghg-emission/dashboard', label: td('nav') }] : []),
    { to: '/sites', label: t('measure') },
    ...(session.user.role === 'org_admin'
      ? [{ to: '/intensity-metrics', label: ti('title') }]
      : []),
    ...(reports !== 'hidden'
      ? [
          {
            to: '/reports',
            label: tr('nav'),
            activeFor: ['/ghg-emission/report'],
            badge: reports === 'locked' ? <Lock className="size-3.5" aria-hidden /> : undefined,
          },
        ]
      : []),
  ]
  return (
    <AppShell
      session={session}
      nav={nav}
      homeHref={orgHome(features)}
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

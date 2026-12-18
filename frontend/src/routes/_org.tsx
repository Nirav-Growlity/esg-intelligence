import { createFileRoute, Outlet } from '@tanstack/react-router'
import { Bot, Factory, FileText, Gauge, LayoutDashboard, Lock, Settings } from 'lucide-react'
import { useTranslations } from 'use-intl'

import { AppShell, type NavItem } from '@/components/app-shell'
import { LanguageSwitch } from '@/components/language-picker'
import { NotificationBell } from '@/components/notifications/notification-bell'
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
  const tn = useTranslations('app.nav')
  const ta = useTranslations('agents')
  const reports = effectiveState(features, 'reports')
  // Dashboard opens the GHG dashboard when the org has it; Measure opens the site list;
  // org admins also get Intensity Metrics, as today's top bar (UserLayout.tsx:470). Reports
  // closes the bar unless its key is hidden, locked ones with a lock (UserLayout.tsx:362, :571).
  const nav: NavItem[] = [
    ...(showsGhgDashboard(features)
      ? [{ to: '/ghg-emission/dashboard', label: td('nav'), icon: LayoutDashboard }]
      : []),
    { to: '/sites', label: t('measure'), icon: Factory },
    ...(session.user.role === 'org_admin'
      ? [{ to: '/intensity-metrics', label: ti('title'), icon: Gauge }]
      : []),
    ...(reports !== 'hidden'
      ? [
          {
            to: '/reports',
            label: tr('nav'),
            // The lock replaces the icon so it still shows when the sidebar is collapsed.
            icon: reports === 'locked' ? Lock : FileText,
            activeFor: ['/ghg-emission/report'],
          },
        ]
      : []),
    ...(session.org?.agentsEnabled
      ? [{ to: '/agent-proposals', label: ta('nav'), icon: Bot }]
      : []),
  ]
  return (
    <AppShell
      session={session}
      nav={nav}
      homeHref={orgHome(features)}
      profileHref="/user/setting"
      showThemeToggle={effectiveState(features, 'theme_switch') === 'enabled'}
      headerActions={
        <>
          {/* Between the assistant and the bell, as today's header (Header/index.tsx:76). */}
          <LanguageSwitch state={effectiveState(features, 'translation')} />
          <NotificationBell />
        </>
      }
      footerNav={[
        // The settings gear of the current app's header (UserLayout.tsx).
        {
          to: '/setting/organization',
          label: tn('accountSettings'),
          icon: Settings,
          activeFor: ['/setting'],
        },
      ]}
    >
      <Outlet />
    </AppShell>
  )
}

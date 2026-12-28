import { createFileRoute, Outlet, useRouterState } from '@tanstack/react-router'
import {
  Bot,
  Cloudy,
  Factory,
  Files,
  FileText,
  Gauge,
  LayoutDashboard,
  Lock,
  ReceiptText,
  Settings,
  UserRound,
} from 'lucide-react'
import { useTranslations } from 'use-intl'

import { AppShell, type NavItem } from '@/components/app-shell'
import { Assistant, AssistantLauncher } from '@/components/assistant/assistant'
import { NotificationBell } from '@/components/notifications/notification-bell'
import { SettingsOverlay } from '@/components/settings/settings-window'
import { SiteFooter } from '@/components/site-footer'
import { effectiveState, orgGate, orgHome, showsGhgDashboard } from '@/lib/access'
import { loadFeatures, goTo, loadSession, useFeatures, useSession } from '@/lib/session'
import { useOpenSettings } from '@/lib/settings'
import { useEnglishUnless } from '@/lib/use-english-unless'

/** The org panel: every page of a client organization. */
export const Route = createFileRoute('/_org')({
  beforeLoad: async ({ context, preload }) => {
    // The site gate can close at any time (a lowered limit, a locked site), so it is
    // checked against the server on every org page, as today's layout does; a hover
    // preload uses the cached session.
    const gate = orgGate(await loadSession(context.queryClient, { fresh: !preload }))
    if (gate !== 'ok') await goTo(gate, context.queryClient)
    await loadFeatures(context.queryClient)
  },
  component: OrgLayout,
})

/** A site's entry and approval pages and the report go without the footer, as today
 * (UserLayout.tsx:34). */
const NO_FOOTER = /\/ghg-emission\/(?!dashboard)/
/** A site's entry pages, opened from Measure, have no page of their own in the sidebar. */
const ENTRY = /^\/ghg-emission\/(?!dashboard|report)/

function OrgLayout() {
  const pathname = useRouterState({ select: (state) => state.location.pathname })
  const session = useSession()
  const features = useFeatures()
  const t = useTranslations('sites')
  const td = useTranslations('dashboard')
  const ti = useTranslations('intensity')
  const tr = useTranslations('reports')
  const tn = useTranslations('app.nav')
  const ta = useTranslations('agents')
  const tdoc = useTranslations('documents')
  const tu = useTranslations('app.userMenu')
  const openSettings = useOpenSettings()
  const translation = effectiveState(features, 'translation')
  useEnglishUnless(translation)
  const reportShown = effectiveState(features, 'reports.ghg') !== 'hidden'
  const reportLocked = effectiveState(features, 'reports.ghg.preview') !== 'enabled'
  // One module per product area, its pages under it (ADR 0033). The dashboard shows when the
  // org has it, Intensity Metrics for org admins (UserLayout.tsx:470), and the report by the
  // Reports page's own rule, a locked one with a lock.
  const nav: NavItem[] = [
    {
      to: '#ghg-emission',
      label: tn('ghgEmission'),
      icon: Cloudy,
      items: [
        ...(showsGhgDashboard(features)
          ? [{ to: '/ghg-emission/dashboard', label: td('nav'), icon: LayoutDashboard }]
          : []),
        {
          to: '/sites',
          label: t('measure'),
          icon: Factory,
          activeFor: ENTRY.test(pathname) ? [pathname] : [],
        },
        ...(session.org?.documentsEnabled
          ? [{ to: '/documents', label: tdoc('nav'), icon: ReceiptText }]
          : []),
        ...(session.user.role === 'org_admin'
          ? [{ to: '/intensity-metrics', label: ti('title'), icon: Gauge }]
          : []),
      ],
    },
    ...(reportShown
      ? [
          {
            to: '#reports',
            label: tr('nav'),
            icon: Files,
            items: [
              {
                to: '/ghg-emission/report',
                label: tn('ghgReport'),
                // The lock replaces the icon so it still shows when the sidebar is collapsed.
                icon: reportLocked ? Lock : FileText,
                activeFor: ['/reports'],
              },
            ],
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
      accountLinks={[
        {
          label: tu('profile'),
          icon: UserRound,
          onOpen: () => openSettings({ section: 'profile' }),
        },
        // The settings gear of the current app's header (UserLayout.tsx).
        {
          label: tn('accountSettings'),
          icon: Settings,
          onOpen: () => openSettings({ section: 'organization' }),
        },
      ]}
      showTheme={effectiveState(features, 'theme_switch') === 'enabled'}
      language={translation}
      headerActions={
        <>
          {session.org?.assistantEnabled && <AssistantLauncher />}
          <NotificationBell />
        </>
      }
      footer={!NO_FOOTER.test(pathname) && <SiteFooter />}
      // Someone else may sign in from another tab; the conversation goes with its person.
      aside={session.org?.assistantEnabled && <Assistant key={session.user.id} />}
    >
      <Outlet />
      <SettingsOverlay />
    </AppShell>
  )
}

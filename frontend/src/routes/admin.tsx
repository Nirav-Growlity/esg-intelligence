import { createFileRoute, Outlet } from '@tanstack/react-router'
import {
  Building2,
  Database,
  History,
  Inbox,
  LayoutDashboard,
  type LucideIcon,
  ScrollText,
  ShieldCheck,
  UserRound,
  Users,
} from 'lucide-react'
import { useTranslations } from 'use-intl'

import { AppShell, type NavItem } from '@/components/app-shell'
import { CountBadge } from '@/components/approvals/count-badge'
import { AdminNotificationBell } from '@/components/notifications/notification-bell'
import { ADMIN_SECTIONS, adminGate, approvalsNavPath, firstAdminPath } from '@/lib/access'
import { usePendingCounts } from '@/lib/approvals/counts'
import { goTo, loadSession, useSession } from '@/lib/session'

const LABELS = {
  '/admin/dashboard': 'dashboard',
  '/admin/organization': 'organizations',
  '/admin/user': 'users',
  '/admin/emission-factors': 'emissionFactors',
  '/admin/role-management': 'roleManagement',
  '/admin/audit-logs': 'growlityAuditLogs',
  '/admin/admin-logs': 'adminLogs',
} as const

const ICONS: Record<keyof typeof LABELS, LucideIcon> = {
  '/admin/dashboard': LayoutDashboard,
  '/admin/organization': Building2,
  '/admin/user': Users,
  '/admin/emission-factors': Database,
  '/admin/role-management': ShieldCheck,
  '/admin/audit-logs': ScrollText,
  '/admin/admin-logs': History,
}

// Emission Factors and Role Management sit under "More" in the current app's admin header.
const IN_MORE = new Set<string>(['/admin/emission-factors', '/admin/role-management'])
// The approvals entry follows Users, as in today's header.
const BEFORE_APPROVALS = new Set<string>(['/admin/dashboard', '/admin/organization', '/admin/user'])

/** The staff panel. Each section also checks its own grant (`requireGrant`). */
export const Route = createFileRoute('/admin')({
  beforeLoad: async ({ context }) => {
    const session = await loadSession(context.queryClient)
    const gate = adminGate(session)
    if (gate !== 'ok') await goTo(gate, context.queryClient)
  },
  component: AdminLayout,
})

function AdminLayout() {
  const tu = useTranslations('app.userMenu')
  const t = useTranslations('app.nav')
  const ta = useTranslations('approvals.nav')
  const session = useSession()
  const grants = session.staff?.grants ?? []
  const approvalsPath = approvalsNavPath(session.staff)
  const counts = usePendingCounts(approvalsPath === '/admin/approvals').data
  const sections = ADMIN_SECTIONS.filter((s) => grants.includes(s.grant)).map((s) => ({
    to: s.path,
    label: t(LABELS[s.path]),
    icon: ICONS[s.path],
  }))
  const more = sections.filter((s) => IN_MORE.has(s.to))
  const nav: NavItem[] = sections.filter((s) => !IN_MORE.has(s.to))
  if (approvalsPath) {
    const waiting = counts ? counts.changes + counts.access : 0
    const at = nav.filter((s) => BEFORE_APPROVALS.has(s.to)).length
    nav.splice(
      at,
      0,
      approvalsPath === '/admin/approvals'
        ? {
            to: approvalsPath,
            label: ta('approvals'),
            icon: Inbox,
            ...(waiting > 0
              ? {
                  badge: <CountBadge count={waiting} />,
                  badgeLabel: ta('waiting', { count: waiting }),
                }
              : {}),
          }
        : { to: approvalsPath, label: ta('accessRequests'), icon: Inbox },
    )
  }
  if (more.length) nav.push({ to: '#more', label: t('more'), items: more })
  return (
    <AppShell
      session={session}
      nav={nav}
      homeHref={firstAdminPath(grants)}
      accountLinks={[{ to: '/admin/user/setting', label: tu('profile'), icon: UserRound }]}
      showTheme
      headerActions={approvalsPath === '/admin/approvals' ? <AdminNotificationBell /> : undefined}
    >
      <Outlet />
    </AppShell>
  )
}

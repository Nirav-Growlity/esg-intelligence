import { createFileRoute, Outlet } from '@tanstack/react-router'
import { useTranslations } from 'use-intl'

import { AppShell, type NavItem } from '@/components/app-shell'
import { ADMIN_SECTIONS, adminGate, firstAdminPath } from '@/lib/access'
import { goTo, loadSession, useSession } from '@/lib/session'

const LABELS = {
  '/admin/organization': 'organizations',
  '/admin/user': 'users',
  '/admin/emission-factors': 'emissionFactors',
  '/admin/role-management': 'roleManagement',
  '/admin/audit-logs': 'growlityAuditLogs',
  '/admin/admin-logs': 'adminLogs',
} as const

// Emission Factors and Role Management sit under "More" in the current app's admin header.
const IN_MORE = new Set<string>(['/admin/emission-factors', '/admin/role-management'])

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
  const t = useTranslations('app.nav')
  const session = useSession()
  const grants = session.staff?.grants ?? []
  const sections = ADMIN_SECTIONS.filter((s) => grants.includes(s.grant)).map((s) => ({
    to: s.path,
    label: t(LABELS[s.path]),
  }))
  const more = sections.filter((s) => IN_MORE.has(s.to))
  const nav: NavItem[] = sections.filter((s) => !IN_MORE.has(s.to))
  if (more.length) nav.push({ to: '#more', label: t('more'), items: more })
  return (
    <AppShell
      session={session}
      nav={nav}
      homeHref={firstAdminPath(grants)}
      profileHref="/admin/user/setting"
      showThemeToggle
    >
      <Outlet />
    </AppShell>
  )
}

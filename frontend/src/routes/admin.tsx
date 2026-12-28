import { createFileRoute, Outlet, useRouterState } from '@tanstack/react-router'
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

import { CustomerNav } from '@/components/admin/customer-nav'
import { useAdminPalette } from '@/components/admin/use-admin-palette'
import { AppShell, type Crumb, type NavItem } from '@/components/app-shell'
import { CountBadge } from '@/components/approvals/count-badge'
import { AdminNotificationBell } from '@/components/notifications/notification-bell'
import { ADMIN_SECTIONS, adminGate, approvalsNavPath, firstAdminPath } from '@/lib/access'
import { customerAt, customerPath } from '@/lib/admin/customers'
import { useSectionLabel } from '@/lib/admin/labels'
import { factorPageAt } from '@/lib/factors'
import { useOrgRow } from '@/lib/admin/orgs'
import { useRecentCustomers } from '@/lib/admin/recent'
import { usePendingCounts } from '@/lib/approvals/counts'
import { goTo, loadSession, useSession } from '@/lib/session'

type SectionPath = (typeof ADMIN_SECTIONS)[number]['path']

const SECTIONS: Record<SectionPath, { label: string; icon: LucideIcon }> = {
  '/admin/dashboard': { label: 'dashboard', icon: LayoutDashboard },
  '/admin/organization': { label: 'organizations', icon: Building2 },
  '/admin/user': { label: 'users', icon: Users },
  '/admin/audit-logs': { label: 'growlityAuditLogs', icon: ScrollText },
  '/admin/admin-logs': { label: 'adminLogs', icon: History },
  '/admin/emission-factors': { label: 'emissionFactors', icon: Database },
  '/admin/role-management': { label: 'roleManagement', icon: ShieldCheck },
}

/** Daily work first, what is set up once last (ADR 0039). Approvals follow Users. */
const ORDER = [
  '/admin/dashboard',
  '/admin/organization',
  '/admin/user',
  'approvals',
  '/admin/audit-logs',
  '/admin/admin-logs',
  '/admin/emission-factors',
  '/admin/role-management',
] as const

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
  const tf = useTranslations('factors.steps')
  const to = useTranslations('admin.organizations')
  const session = useSession()
  const grants = session.staff?.grants ?? []
  const approvalsPath = approvalsNavPath(session.staff)
  const counts = usePendingCounts(approvalsPath === '/admin/approvals').data
  const pathname = useRouterState({ select: (state) => state.location.pathname })
  const sectionLabel = useSectionLabel()
  const palette = useAdminPalette()

  // The customer the page is about, else the last one opened, stays folded out.
  const at = customerAt(pathname)
  const lastOpen = useRecentCustomers((state) => state.openId)
  const customer = useOrgRow(at?.orgId ?? lastOpen)

  const nav = ORDER.flatMap((path): NavItem[] => {
    if (path === 'approvals') {
      if (!approvalsPath) return []
      const decides = approvalsPath === '/admin/approvals'
      const waiting = decides && counts ? counts.changes + counts.access : 0
      return [
        {
          to: approvalsPath,
          label: ta(decides ? 'approvals' : 'accessRequests'),
          icon: Inbox,
          ...(waiting > 0 && {
            badge: <CountBadge count={waiting} />,
            badgeLabel: ta('waiting', { count: waiting }),
          }),
        },
      ]
    }
    const section = ADMIN_SECTIONS.find((s) => s.path === path)
    if (!section || !grants.includes(section.grant)) return []
    return [
      {
        to: path,
        label: t(SECTIONS[path].label as 'dashboard'),
        icon: SECTIONS[path].icon,
        ...(path === '/admin/organization' &&
          customer && {
            below: <CustomerNav key={customer.id} org={customer} section={at?.section ?? null} />,
            ...(at && { current: false as const }),
          }),
      },
    ]
  })

  const factors = factorPageAt(pathname)
  const crumbs: Crumb[] | undefined =
    at && customer
      ? [
          { label: t('organizations'), to: '/admin/organization' },
          { label: customer.companyName, to: customerPath(customer.id) },
          { label: sectionLabel(at.section) },
        ]
      : factors
        ? [
            {
              label: t('emissionFactors'),
              to: '/admin/emission-factors',
              keepSearch: true as const,
            },
            ...(factors.step
              ? [
                  {
                    label: factors.code,
                    to: `/admin/emission-factors/${factors.code}`,
                    keepSearch: true as const,
                  },
                  { label: tf(factors.step) },
                ]
              : [{ label: factors.code }]),
          ]
        : pathname === '/admin/organization/create'
          ? [{ label: t('organizations'), to: '/admin/organization' }, { label: to('createTitle') }]
          : undefined

  return (
    <AppShell
      session={session}
      nav={nav}
      homeHref={firstAdminPath(grants)}
      accountLinks={[{ to: '/admin/user/setting', label: tu('profile'), icon: UserRound }]}
      showTheme
      crumbs={crumbs}
      palette={palette}
      headerActions={approvalsPath === '/admin/approvals' ? <AdminNotificationBell /> : undefined}
    >
      <Outlet />
    </AppShell>
  )
}

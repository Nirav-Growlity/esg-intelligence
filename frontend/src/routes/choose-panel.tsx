import { createFileRoute, Link, redirect } from '@tanstack/react-router'
import { Building2, ChevronRight, ShieldCheck } from 'lucide-react'
import type { ReactNode } from 'react'
import { useTranslations } from 'use-intl'

import { AuthLayout } from '@/components/auth-layout'
import { loadSession } from '@/lib/session'

export const Route = createFileRoute('/choose-panel')({
  beforeLoad: async ({ context }) => {
    const session = await loadSession(context.queryClient)
    if (!session) throw redirect({ to: '/login' })
    if (session.impersonation || !session.org || !session.staff) throw redirect({ to: '/' })
    return { session }
  },
  component: ChoosePanelPage,
})

function ChoosePanelPage() {
  const t = useTranslations('auth.choosePanel')
  const { session } = Route.useRouteContext()
  return (
    <AuthLayout title={t('welcome', { name: session.user.name })} footer={false}>
      <p className="-mt-3 text-muted-foreground">{t('whereToGo')}</p>
      <nav className="grid gap-3">
        <PanelLink
          to="/"
          search={{ panel: 'org' }}
          icon={<Building2 className="size-5" />}
          title={t('myOrganization')}
          detail={session.org?.companyName}
        />
        <PanelLink
          to="/admin"
          icon={<ShieldCheck className="size-5" />}
          title={t('adminPanel')}
          detail={t('adminConsole')}
        />
      </nav>
    </AuthLayout>
  )
}

function PanelLink({
  to,
  search,
  icon,
  title,
  detail,
}: {
  to: '/' | '/admin'
  search?: { panel: 'org' }
  icon: ReactNode
  title: string
  detail?: string
}) {
  return (
    <Link
      to={to}
      search={search}
      className="group flex items-center gap-4 rounded-[14px] border bg-card p-4 transition-colors outline-none hover:border-primary/50 hover:bg-accent focus-visible:ring-3 focus-visible:ring-ring/50"
    >
      <span className="flex size-10 shrink-0 items-center justify-center rounded-full bg-accent text-accent-foreground group-hover:bg-background">
        {icon}
      </span>
      <span className="grid min-w-0 flex-1 gap-0.5">
        <span className="font-medium">{title}</span>
        {detail && <span className="truncate text-sm text-muted-foreground">{detail}</span>}
      </span>
      <ChevronRight className="size-4 text-muted-foreground" aria-hidden />
    </Link>
  )
}

import { Building2, ShieldX, TriangleAlert } from 'lucide-react'
import { useTranslations } from 'use-intl'

import { DeadEnd } from '@/components/dead-end'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { useOpenSettings } from '@/lib/settings'

/** The org has no live site yet (O1 rule 3, EmptyDashboard.tsx). */
export function EmptyDashboard() {
  const t = useTranslations('dashboard.empty')
  const openSettings = useOpenSettings()
  return (
    <DeadEnd
      icon={Building2}
      title={t('title')}
      body={t('body')}
      action={
        <Button onClick={() => openSettings({ section: 'sites-users' })}>{t('action')}</Button>
      }
    />
  )
}

/** A site outside the caller's assignment (page.tsx:55). */
export function ForbiddenSite() {
  const t = useTranslations('dashboard.forbidden')
  return <DeadEnd icon={ShieldX} label={t('label')} title={t('title')} body={t('body')} />
}

/** Today's page spins forever on a server error (O1); this says so and offers a retry. */
export function DashboardError({ onRetry }: { onRetry: () => void }) {
  const t = useTranslations('dashboard.error')
  return (
    <DeadEnd
      icon={TriangleAlert}
      title={t('title')}
      action={
        <Button variant="outline" onClick={onRetry}>
          {t('retry')}
        </Button>
      }
    />
  )
}

/** The four KPI cards it stands for (kpi-cards.tsx). */
export function KpiSkeleton() {
  return (
    <div className="@container" aria-hidden>
      <div className="grid gap-3 @xl:grid-cols-3 @4xl:grid-cols-5">
        <Card size="sm" className="gap-3 px-4 @xl:col-span-3 @4xl:col-span-2">
          <Skeleton className="h-5 w-28" />
          <Skeleton className="h-9 w-48" />
          <Skeleton className="h-2 w-full rounded-full" />
        </Card>
        {Array.from({ length: 3 }, (_, i) => (
          <Card key={i} size="sm" className="gap-2 px-4">
            <Skeleton className="h-5 w-24" />
            <Skeleton className="h-7.5 w-32" />
            <Skeleton className="mt-auto h-4 w-full" />
          </Card>
        ))}
      </div>
    </div>
  )
}

/** The KPI cards and charts it stands for, in their grids (kpi-cards.tsx, chart-card.tsx). */
export function DashboardSkeleton() {
  return (
    <div className="grid gap-6" aria-hidden>
      <KpiSkeleton />
      <div className="grid gap-4 xl:grid-cols-2">
        {Array.from({ length: 2 }, (_, i) => (
          <Card key={i}>
            <CardHeader>
              <Skeleton className="h-5 w-40" />
            </CardHeader>
            <CardContent>
              <Skeleton className="h-72 w-full" />
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  )
}

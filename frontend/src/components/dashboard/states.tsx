import { Link } from '@tanstack/react-router'
import { Building2, ShieldX, TriangleAlert } from 'lucide-react'
import { useTranslations } from 'use-intl'

import { DeadEnd } from '@/components/dead-end'
import { Button, buttonVariants } from '@/components/ui/button'
import { Card, CardContent, CardHeader } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'

/** The org has no live site yet (O1 rule 3, EmptyDashboard.tsx). */
export function EmptyDashboard() {
  const t = useTranslations('dashboard.empty')
  return (
    <DeadEnd
      icon={Building2}
      title={t('title')}
      body={t('body')}
      action={
        <Link
          to="/setting/$tab"
          params={{ tab: 'sites-users' }}
          className={buttonVariants({ variant: 'default' })}
        >
          {t('action')}
        </Link>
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

/** The filters, KPI cards and charts it stands for, in their grids (filters-bar.tsx,
 * kpi-cards.tsx, chart-card.tsx). */
export function DashboardSkeleton() {
  return (
    <div className="grid gap-6" aria-hidden>
      <div className="flex flex-wrap items-end gap-3">
        {['w-56', 'w-32', 'w-44'].map((width) => (
          <div key={width} className="grid gap-1.5">
            <Skeleton className="h-4 w-20" />
            <Skeleton className={`h-8 ${width}`} />
          </div>
        ))}
      </div>
      <div className="grid gap-3 sm:grid-cols-3 xl:grid-cols-5">
        <Card size="sm" className="gap-3 px-4 sm:col-span-3 xl:col-span-2">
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

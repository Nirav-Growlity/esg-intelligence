import { Navigate } from '@tanstack/react-router'
import { TriangleAlert } from 'lucide-react'
import { useTranslations } from 'use-intl'

import { ApiError } from '@/api/fetcher'
import { ForbiddenSite } from '@/components/dashboard/states'
import { DeadEnd } from '@/components/dead-end'
import { SiteMissing } from '@/components/ghg/site-shell'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'

/** Why a summary can't be shown: no such site, not this person's site, or a failed request. */
export function SummaryError({ error, onRetry }: { error: unknown; onRetry: () => void }) {
  const t = useTranslations('summary.error')
  const td = useTranslations('dashboard.error')
  if (error instanceof ApiError && error.status === 404) return <SiteMissing />
  if (error instanceof ApiError && error.status === 403) {
    // Switched off while the page was open; the route asks only when it opens.
    if (error.problem.detail === 'Feature unavailable')
      return <Navigate to="/feature-unavailable" />
    return <ForbiddenSite />
  }
  return (
    <DeadEnd
      icon={TriangleAlert}
      title={t('title')}
      action={
        <Button variant="outline" onClick={onRetry}>
          {td('retry')}
        </Button>
      }
    />
  )
}

/** Four figure cards, in the grid of `scope-cards.tsx`. */
export function CardsSkeleton() {
  return (
    <div className="@container" aria-hidden>
      <div className="grid gap-3 @md:grid-cols-2 @4xl:grid-cols-4">
        {Array.from({ length: 4 }, (_, i) => (
          <Card key={i} size="sm" className="min-h-36 gap-2 px-4">
            <Skeleton className="h-5 w-24" />
            <Skeleton className="h-7.5 w-32" />
            <Skeleton className="mt-auto h-4 w-full" />
          </Card>
        ))}
      </div>
    </div>
  )
}

/** A titled card with one block of content. */
export function BlockSkeleton({ className = 'h-72' }: { className?: string }) {
  return (
    <Card aria-hidden>
      <CardHeader>
        <Skeleton className="h-5 w-40" />
      </CardHeader>
      <CardContent>
        <Skeleton className={`w-full ${className}`} />
      </CardContent>
    </Card>
  )
}

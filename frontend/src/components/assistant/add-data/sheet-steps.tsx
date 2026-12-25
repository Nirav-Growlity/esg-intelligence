import { TriangleAlert } from 'lucide-react'
import type { ReactNode } from 'react'
import { useTranslations } from 'use-intl'

import { Alert, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'

/** What a screen shows, over a bar with what is open on the left and the next action on the
 * right. */
export function StepFrame({
  children,
  status,
  actions,
  busy = false,
}: {
  children: ReactNode
  status?: ReactNode
  actions: ReactNode
  /** Something is being made from what is shown, so nothing in it may change. */
  busy?: boolean
}) {
  return (
    <>
      <div
        inert={busy}
        className="-mx-1 grid min-h-0 flex-1 grid-cols-[minmax(0,1fr)] content-start gap-5 overflow-y-auto overscroll-contain px-1 pb-1"
      >
        {children}
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-3">
        <div className="min-w-0 flex-1 basis-60 text-muted-foreground tabular-nums">{status}</div>
        <div className="ml-auto flex flex-wrap justify-end gap-2">{actions}</div>
      </div>
    </>
  )
}

/** Stands for a list that is still being read. */
export function Lines({ count = 4 }: { count?: number }) {
  return (
    <div aria-hidden className="divide-y rounded-xl border bg-card">
      {Array.from({ length: count }, (_, n) => (
        <div key={n} className="flex items-center justify-between gap-6 px-3 py-3.5">
          <Skeleton className="h-5 w-2/5" />
          <Skeleton className="h-5 w-1/5" />
        </div>
      ))}
    </div>
  )
}

export function Problem({ children, onRetry }: { children: ReactNode; onRetry?: () => void }) {
  const t = useTranslations('assistant.addData')
  return (
    <Alert className="text-warning">
      <TriangleAlert />
      <AlertTitle className="flex flex-wrap items-center justify-between gap-2">
        <span className="min-w-0 [overflow-wrap:anywhere]">{children}</span>
        {onRetry && (
          <Button variant="outline" size="sm" onClick={onRetry}>
            {t('retry')}
          </Button>
        )}
      </AlertTitle>
    </Alert>
  )
}

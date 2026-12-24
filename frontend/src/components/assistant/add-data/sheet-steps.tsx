import { Check, TriangleAlert } from 'lucide-react'
import { type ReactNode, use, useEffect } from 'react'
import { useTranslations } from 'use-intl'

import { Alert, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { Spinner } from '@/components/ui/spinner'
import { Announce, type SheetStep, STEPS } from '@/lib/assistant/sheet-steps'
import { cn } from '@/lib/utils'

/** Where the person is between the file and its entries. */
export function StepList({ step }: { step: SheetStep }) {
  const t = useTranslations('assistant.addData.steps')
  const at = STEPS.indexOf(step)
  return (
    <>
      <p className="text-muted-foreground sm:hidden">
        {t('of', { step: at + 1, count: STEPS.length })}:{' '}
        <span className="font-medium text-foreground">{t(step)}</span>
      </p>
      <ol aria-label={t('label')} className="hidden flex-wrap items-center gap-x-5 sm:flex">
        {STEPS.map((name, n) => (
          <li
            key={name}
            aria-current={name === step ? 'step' : undefined}
            className={cn(
              'flex min-h-8 items-center gap-2',
              name === step ? 'font-medium' : 'text-muted-foreground',
            )}
          >
            <span
              aria-hidden
              className={cn(
                'grid size-5 shrink-0 place-items-center rounded-full border text-xs tabular-nums',
                n === at && 'border-primary bg-primary text-primary-foreground',
                n < at && 'border-transparent bg-accent text-accent-foreground',
              )}
            >
              {n < at ? <Check className="size-3" /> : n + 1}
            </span>
            {t(name)}
          </li>
        ))}
      </ol>
    </>
  )
}

/** One step: what it shows, over a bar with what is open on the left and the next action on the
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
  /** The next step is being made from what is shown, so nothing in it may change. */
  busy?: boolean
}) {
  return (
    <>
      <div
        inert={busy}
        className="-mx-1 grid min-h-0 flex-1 content-start gap-5 overflow-y-auto overscroll-contain px-1 pb-1"
      >
        {children}
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-3">
        <div className="min-w-0 flex-1 basis-60 text-muted-foreground">{status}</div>
        <div className="ml-auto flex flex-wrap justify-end gap-2">{actions}</div>
      </div>
    </>
  )
}

export function Reading({ text }: { text: string }) {
  const announce = use(Announce)
  useEffect(() => {
    announce(text)
    return () => announce('')
  }, [announce, text])
  return (
    <div className="grid gap-4">
      <p className="flex items-center gap-2 font-medium">
        <Spinner aria-hidden />
        {text}
      </p>
      <div aria-hidden className="grid gap-px rounded-xl border bg-card">
        {Array.from({ length: 5 }, (_, n) => (
          <div key={n} className="grid gap-4 p-3 sm:grid-cols-[1fr_1.2fr_15rem]">
            <Skeleton className="h-5 w-2/3" />
            <Skeleton className="h-5 w-full" />
            <Skeleton className="h-8 w-full" />
          </div>
        ))}
      </div>
    </div>
  )
}

export function Problem({ children, onRetry }: { children: ReactNode; onRetry?: () => void }) {
  const t = useTranslations('assistant.addData.columns')
  return (
    <Alert className="text-warning">
      <TriangleAlert />
      <AlertTitle className="flex flex-wrap items-center justify-between gap-2">
        {children}
        {onRetry && (
          <Button variant="outline" size="sm" onClick={onRetry}>
            {t('retry')}
          </Button>
        )}
      </AlertTitle>
    </Alert>
  )
}

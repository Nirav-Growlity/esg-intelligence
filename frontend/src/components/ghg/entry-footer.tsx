import { ArrowLeft, ArrowRight } from 'lucide-react'
import type { ReactNode } from 'react'
import { useTranslations } from 'use-intl'

import type { EntryRow } from '@/api/generated/model'
import { EntryLink } from '@/components/ghg/entry-link'
import { Button, buttonVariants } from '@/components/ui/button'
import { useAmount } from '@/lib/ghg/api'
import { neighbours, type Step } from '@/lib/ghg/questions'
import { footerTotal } from '@/lib/ghg/totals'

/** The total of the page's rows for the month (a category's: of its methodology) and the way
 * to the previous and next step of the scope (AssessmentFooterV2.tsx). */
export function EntryFooter({
  siteId,
  step,
  name,
  month,
  year,
  rows,
}: {
  siteId: string
  step: Step
  name: string
  month: number
  year: number
  rows: EntryRow[] | undefined
}) {
  const t = useTranslations('ghg.footer')
  const tc = useTranslations('app.common')
  const amount = useAmount()
  const { previous, next } = neighbours(step)
  const search = { month: String(month), year: String(year) }
  const link = (target: Step | undefined, variant: 'outline' | 'default', content: ReactNode) =>
    target ? (
      <EntryLink
        siteId={siteId}
        step={target}
        search={search}
        className={buttonVariants({ variant })}
      >
        {content}
      </EntryLink>
    ) : (
      <Button variant={variant} disabled>
        {content}
      </Button>
    )

  return (
    <footer
      data-page-bar
      className="sticky bottom-0 z-10 -mx-4 mt-auto -mb-6 flex items-center gap-2 border-t bg-background px-4 py-2 md:-mx-6 md:rounded-b-xl md:px-6 lg:-mx-8 lg:px-8"
    >
      <div className="min-w-0 flex-1">
        <p className="truncate text-xs font-medium text-muted-foreground uppercase">
          {step.code === 'Q19' ? t('avoided', { name }) : t('from', { name })}
        </p>
        <p className="text-xl leading-tight font-medium tracking-[-0.01em] tabular-nums">
          {amount(footerTotal(rows ?? []))}{' '}
          <span className="text-xs font-normal tracking-normal text-muted-foreground">
            {t('unit')}
          </span>
        </p>
      </div>
      {link(
        previous,
        'outline',
        <>
          <ArrowLeft data-icon="inline-start" />
          {tc('previous')}
        </>,
      )}
      {link(
        next,
        'default',
        <>
          {tc('next')}
          <ArrowRight data-icon="inline-end" />
        </>,
      )}
    </footer>
  )
}

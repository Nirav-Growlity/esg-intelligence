import { ChevronLeft, ChevronRight } from 'lucide-react'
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
  const t = useTranslations('ghg')
  const amount = useAmount()
  const { previous, next } = neighbours(step)
  const search = { month: String(month), year: String(year) }
  const link = (target: Step | undefined, label: string, icon: 'prev' | 'next') =>
    target ? (
      <EntryLink
        siteId={siteId}
        step={target}
        search={search}
        aria-label={label}
        title={label}
        className={buttonVariants({ variant: 'outline', size: 'icon-sm' })}
      >
        {icon === 'prev' ? <ChevronLeft /> : <ChevronRight />}
      </EntryLink>
    ) : (
      <Button variant="outline" size="icon-sm" aria-label={label} title={label} disabled>
        {icon === 'prev' ? <ChevronLeft /> : <ChevronRight />}
      </Button>
    )

  return (
    <footer className="sticky bottom-0 z-10 -mx-4 mt-6 -mb-6 flex items-center gap-3 border-t bg-background px-4 py-3 md:-mx-6 md:px-6 lg:-mx-8 lg:px-8">
      <div className="flex min-w-0 flex-1 flex-wrap items-baseline gap-x-3 gap-y-0.5">
        <span className="truncate text-sm text-muted-foreground">
          {step.code === 'Q19' ? t('footer.avoided', { name }) : t('footer.from', { name })}
        </span>
        <span className="text-lg font-semibold tabular-nums">
          {amount(footerTotal(rows ?? []))}{' '}
          <span className="text-sm font-normal text-muted-foreground">{t('footer.unit')}</span>
        </span>
      </div>
      {link(previous, t('footer.previousLabel'), 'prev')}
      {link(next, t('footer.nextLabel'), 'next')}
    </footer>
  )
}

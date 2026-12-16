import { Link } from '@tanstack/react-router'
import { ChevronLeft, ChevronRight } from 'lucide-react'
import { useTranslations } from 'use-intl'

import type { EntryRow } from '@/api/generated/model'
import { Button, buttonVariants } from '@/components/ui/button'
import { useAmount } from '@/lib/ghg/api'
import { entryParams, neighbours } from '@/lib/ghg/questions'
import { footerTotal } from '@/lib/ghg/totals'

/** The question's total for the month and the way to the scope's previous and next question
 * (AssessmentFooterV2.tsx). */
export function EntryFooter({
  siteId,
  code,
  month,
  year,
  rows,
}: {
  siteId: string
  code: string
  month: number
  year: number
  rows: EntryRow[] | undefined
}) {
  const t = useTranslations('ghg')
  const amount = useAmount()
  const { previous, next } = neighbours(code)
  const name = t(`questions.${code}.name`)
  const search = { month: String(month), year: String(year) }
  const step = (target: typeof previous, label: string, icon: 'prev' | 'next') =>
    target ? (
      <Link
        to="/ghg-emission/$siteId/$scopeSlug/$categorySlug"
        params={entryParams(siteId, target.code)}
        search={search}
        aria-label={label}
        title={label}
        className={buttonVariants({ variant: 'outline', size: 'icon-sm' })}
      >
        {icon === 'prev' ? <ChevronLeft /> : <ChevronRight />}
      </Link>
    ) : (
      <Button variant="outline" size="icon-sm" aria-label={label} title={label} disabled>
        {icon === 'prev' ? <ChevronLeft /> : <ChevronRight />}
      </Button>
    )

  return (
    <footer className="sticky bottom-0 z-10 -mx-4 mt-6 -mb-6 flex items-center gap-3 border-t bg-background px-4 py-3 md:-mx-6 md:px-6 lg:-mx-8 lg:px-8">
      <div className="flex min-w-0 flex-1 flex-wrap items-baseline gap-x-3 gap-y-0.5">
        <span className="truncate text-sm text-muted-foreground">
          {code === 'Q19' ? t('footer.avoided', { name }) : t('footer.from', { name })}
        </span>
        <span className="text-lg font-semibold tabular-nums">
          {amount(footerTotal(rows ?? []))}{' '}
          <span className="text-sm font-normal text-muted-foreground">{t('footer.unit')}</span>
        </span>
      </div>
      {step(previous, t('footer.previousLabel'), 'prev')}
      {step(next, t('footer.nextLabel'), 'next')}
    </footer>
  )
}

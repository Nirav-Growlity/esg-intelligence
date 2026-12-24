import { type ReactNode, useId } from 'react'
import { useTranslations } from 'use-intl'

import type { ResultPart } from '@/api/generated/model'
import { useMonths, useSites } from '@/lib/assistant/use-labels'
import { useFormatDate } from '@/lib/format'

/** A result's frame: what it is, which period and sites it covers, and when it was read. */
export function ResultFrame({
  title,
  result,
  before,
  unit,
  controls,
  children,
}: {
  title: string
  result: ResultPart['result']
  /** The period it is compared with. */
  before?: string
  unit?: string
  controls?: ReactNode
  children: ReactNode
}) {
  const t = useTranslations('assistant.result')
  const id = useId()
  const months = useMonths()
  const sites = useSites()
  const formatDate = useFormatDate()
  const period = months.range(result.start, result.end)
  return (
    <section
      aria-labelledby={id}
      className="min-w-0 animate-reveal overflow-hidden rounded-xl border bg-card"
    >
      <header className="grid gap-2 px-3 pt-3 pb-2">
        <div>
          <h3 id={id} className="font-medium">
            {title}
          </h3>
          <p className="text-xs text-muted-foreground">
            {[
              before ? t('versus', { period, before }) : period,
              sites(result.sites, result.siteCount),
              unit,
            ]
              .filter(Boolean)
              .join(', ')}
          </p>
        </div>
        {controls}
      </header>
      {children}
      <footer className="border-t px-3 py-2 text-xs text-muted-foreground">
        {'approvedOnly' in result && result.approvedOnly && `${t('approvedOnly')}. `}
        {t('asOf', { at: formatDate(result.at, true) })}
      </footer>
    </section>
  )
}

export function ResultEmpty({ children }: { children: ReactNode }) {
  return <p className="px-3 pt-1 pb-4 text-muted-foreground">{children}</p>
}

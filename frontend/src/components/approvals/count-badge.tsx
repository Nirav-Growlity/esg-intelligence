import { useTranslations } from 'use-intl'

import { Badge } from '@/components/ui/badge'
import { badgeText } from '@/lib/approvals/counts'
import { cn } from '@/lib/utils'

/** How many approvals wait: hidden at 0, "99+" above 99, read out as "{count} waiting". */
export function CountBadge({
  count,
  className,
}: {
  count: number | undefined
  className?: string
}) {
  const t = useTranslations('approvals.nav')
  const text = badgeText(count)
  if (text === null) return null
  return (
    <Badge
      aria-label={t('waiting', { count: count ?? 0 })}
      className={cn('h-4.5 min-w-4.5 px-1.5 text-[11px] tabular-nums', className)}
    >
      {text}
    </Badge>
  )
}

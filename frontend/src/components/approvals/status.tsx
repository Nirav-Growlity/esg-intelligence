import { useFormatter, useTranslations } from 'use-intl'

import type { AccessRow } from '@/api/generated/model'
import { Badge } from '@/components/ui/badge'
import { accessBadge, type AccessTone } from '@/lib/approvals/access'
import { cn } from '@/lib/utils'

export type Tone = AccessTone | 'danger' | 'primary'

const TONES: Record<Tone, string> = {
  warning: 'border-warning/40 bg-warning/10 text-warning',
  success: 'border-success/40 bg-success/10 text-success',
  danger: 'border-destructive/40 bg-destructive/10 text-destructive',
  primary: 'border-primary/40 bg-primary/10 text-primary',
  muted: 'border-transparent bg-muted text-muted-foreground',
  outline: 'border-border text-foreground',
}

/** A status chip in one of the approval tones. */
export function StatusBadge({ tone, children }: { tone: Tone; children: React.ReactNode }) {
  return (
    <Badge variant="outline" className={cn('font-normal', TONES[tone])}>
      {children}
    </Badge>
  )
}

/** An access request's state; an active grant shows when it ends. */
export function AccessStateBadge({ row }: { row: Pick<AccessRow, 'state' | 'expiresAt'> }) {
  const t = useTranslations('approvals.access')
  const format = useFormatter()
  const badge = accessBadge(row)
  const label = badge.key
    ? badge.until
      ? t('activeUntil', {
          time: format.dateTime(new Date(badge.until), { hour: '2-digit', minute: '2-digit' }),
        })
      : t(`states.${badge.key}`)
    : row.state
  return <StatusBadge tone={badge.tone}>{label}</StatusBadge>
}

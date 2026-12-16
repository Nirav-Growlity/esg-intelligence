import type { LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'

import {
  Empty,
  EmptyContent,
  EmptyDescription,
  EmptyHeader,
  EmptyMedia,
  EmptyTitle,
} from '@/components/ui/empty'

/** A full-width notice for pages that end a path: access denied, unavailable, not found. */
export function DeadEnd({
  icon: Icon,
  label,
  title,
  body,
  action,
}: {
  icon: LucideIcon
  label?: string
  title: string
  body?: string
  action?: ReactNode
}) {
  return (
    <Empty className="mx-auto max-w-md py-20">
      <EmptyHeader>
        <EmptyMedia variant="icon" className="size-12 rounded-full text-muted-foreground">
          <Icon className="size-5" aria-hidden />
        </EmptyMedia>
        {label && <p className="text-sm font-medium text-muted-foreground">{label}</p>}
        <EmptyTitle>
          <h1 className="text-xl font-semibold tracking-[-0.015em]">{title}</h1>
        </EmptyTitle>
        {body && <EmptyDescription>{body}</EmptyDescription>}
      </EmptyHeader>
      {action && <EmptyContent>{action}</EmptyContent>}
    </Empty>
  )
}

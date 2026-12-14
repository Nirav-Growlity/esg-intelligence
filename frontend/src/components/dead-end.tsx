import type { LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'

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
    <div className="mx-auto flex max-w-md flex-col items-center gap-3 py-20 text-center">
      <span className="mb-2 flex size-12 items-center justify-center rounded-full bg-muted text-muted-foreground">
        <Icon className="size-5" aria-hidden />
      </span>
      {label && <p className="text-sm font-medium text-muted-foreground">{label}</p>}
      <h1 className="text-xl font-semibold tracking-[-0.015em]">{title}</h1>
      {body && <p className="text-sm text-muted-foreground">{body}</p>}
      {action && <div className="mt-3">{action}</div>}
    </div>
  )
}

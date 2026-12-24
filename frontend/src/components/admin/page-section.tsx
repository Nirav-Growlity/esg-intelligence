import { type ReactNode, useId } from 'react'

import { cn } from '@/lib/utils'

/** A titled part of an admin page, with its own actions beside the title. */
export function PageSection({
  title,
  badge,
  actions,
  children,
  className,
}: {
  title: string
  badge?: ReactNode
  actions?: ReactNode
  children: ReactNode
  className?: string
}) {
  const id = useId()
  return (
    <section aria-labelledby={id} className={cn('min-w-0', className)}>
      <header className="mb-3 flex min-h-8 flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <div className="flex min-w-0 flex-wrap items-center gap-2">
          <h2 id={id} className="text-base font-medium">
            {title}
          </h2>
          {badge}
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
      </header>
      {children}
    </section>
  )
}

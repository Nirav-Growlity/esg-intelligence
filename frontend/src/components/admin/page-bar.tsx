import type { ReactNode } from 'react'

import { cn } from '@/lib/utils'

/** The bar at the foot of a page that holds its next step, in reach however long the page is.
 * The shell lays the page out for it, so it has to be a direct child of the page. */
export function PageBar({
  label,
  className,
  children,
}: {
  label: string
  className?: string
  children: ReactNode
}) {
  return (
    <div
      role="region"
      aria-label={label}
      data-page-bar="edit"
      className={cn(
        'sticky bottom-0 z-10 -mx-4 mt-auto -mb-6 flex flex-wrap items-center gap-2 border-t bg-background px-4 py-2 md:-mx-6 md:rounded-b-xl md:px-6 lg:-mx-8 lg:px-8',
        className,
      )}
    >
      {children}
    </div>
  )
}

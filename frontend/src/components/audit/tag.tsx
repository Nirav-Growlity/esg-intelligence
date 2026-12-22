import type { ReactNode } from 'react'

import { Badge } from '@/components/ui/badge'

/** A fact of a log that filters the list to itself. */
export function Tag({ children, onClick }: { children: ReactNode; onClick: () => void }) {
  return (
    <Badge
      render={<button type="button" />}
      onClick={(e) => {
        e.stopPropagation()
        onClick()
      }}
      className="max-w-56 cursor-pointer truncate bg-accent font-normal text-accent-foreground hover:bg-accent/70"
    >
      {children}
    </Badge>
  )
}

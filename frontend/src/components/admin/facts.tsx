import type { ReactNode } from 'react'

import { cn } from '@/lib/utils'

export interface Fact {
  label: string
  value: ReactNode
  /** Takes the whole row. */
  wide?: boolean
}

/** Labels and what they say: beside each other in a side column, or in a grid across a card. */
export function Facts({ items, layout }: { items: Fact[]; layout: 'side' | 'grid' }) {
  return (
    <dl
      className={cn(
        'text-sm',
        layout === 'side'
          ? 'grid gap-2.5'
          : 'grid grid-cols-1 gap-x-6 gap-y-4 min-[26rem]:grid-cols-2 lg:grid-cols-4',
      )}
    >
      {items.map(({ label, value, wide }) => (
        <div
          key={label}
          className={cn(
            'min-w-0',
            layout === 'side' && 'grid grid-cols-[8.75rem_minmax(0,1fr)] gap-x-4',
            layout === 'grid' && wide && 'col-span-full',
          )}
        >
          <dt className="text-muted-foreground">{label}</dt>
          <dd className={cn('min-w-0 [overflow-wrap:anywhere]', layout === 'grid' && 'mt-0.5')}>
            {value || <span className="text-muted-foreground">—</span>}
          </dd>
        </div>
      ))}
    </dl>
  )
}

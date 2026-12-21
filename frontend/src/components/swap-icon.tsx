import type { ReactNode } from 'react'

import { cn } from '@/lib/utils'

const LAYER = 'col-start-1 row-start-1 transition-[opacity,scale,filter] duration-200 ease-out'
const HIDDEN = 'scale-80 opacity-0 blur-xs'

/** Two icons in one place: the shown one crossfades in over the other with a slight scale and blur
 * (DESIGN.md), instead of cutting. */
export function SwapIcon({ showOn, on, off }: { showOn: boolean; on: ReactNode; off: ReactNode }) {
  return (
    <span data-icon="swap" className="inline-grid place-items-center">
      <span className={cn(LAYER, showOn && HIDDEN)}>{off}</span>
      <span className={cn(LAYER, !showOn && HIDDEN)}>{on}</span>
    </span>
  )
}

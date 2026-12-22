import type { KeyboardEvent } from 'react'

/** Escape cancels an edit in place, and stays there so it doesn't close the window around it. */
export const onEscape = (cancel: () => void) => (event: KeyboardEvent) => {
  if (event.key !== 'Escape') return
  event.stopPropagation()
  cancel()
}

import { useSyncExternalStore } from 'react'

const query = () => window.matchMedia('(min-width: 1024px)')

function subscribe(onChange: () => void) {
  const mql = query()
  mql.addEventListener('change', onChange)
  return () => mql.removeEventListener('change', onChange)
}

/** Whether there is room for a list and its details side by side. */
export const useIsWide = () => useSyncExternalStore(subscribe, () => query().matches)

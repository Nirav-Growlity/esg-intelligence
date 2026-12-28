import { useRouter } from '@tanstack/react-router'

import { openPlace } from './place'

/** Reads the page the person has open at the moment they ask. */
export function usePlace() {
  const router = useRouter()
  return () => {
    const { pathname, search, state } = router.state.location
    return openPlace(pathname, search, state.settings?.section)
  }
}

import { useEffect, useState } from 'react'

import { useDebounced } from '@/lib/use-debounced'

/** The search box of a log: what is typed settles before it filters, and chips and quick views
 * that change the search from outside show in the box. */
export function useSearchText(q: string | undefined, onSettled: (q: string | undefined) => void) {
  const [text, setText] = useState(q ?? '')
  const settled = useDebounced(text)
  useEffect(() => {
    if (settled !== (q ?? '')) onSettled(settled || undefined)
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only the settled text drives this
  }, [settled])
  const [shownQ, setShownQ] = useState(q)
  if (shownQ !== q) {
    setShownQ(q)
    setText(q ?? '')
  }
  return [text, setText] as const
}

import { useState } from 'react'
import { useTranslations } from 'use-intl'

import { Button } from '@/components/ui/button'

/** The first rows of a long list, and a button that opens the rest in place. */
export function useFirst<T>(rows: readonly T[], few = 8) {
  const t = useTranslations('assistant.result')
  const [all, setAll] = useState(false)
  // One or two rows more are shorter than the button that would hide them.
  const long = rows.length > few + 2
  return {
    rows: long && !all ? rows.slice(0, few) : rows,
    more: long ? (
      <div className="px-1.5 pb-1.5">
        <Button variant="ghost" size="sm" aria-expanded={all} onClick={() => setAll(!all)}>
          {all ? t('showFewer') : t('showAll', { count: rows.length })}
        </Button>
      </div>
    ) : null,
  }
}

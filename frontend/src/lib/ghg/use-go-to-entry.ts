import { useNavigate } from '@tanstack/react-router'

import { entryTarget, METHODOLOGY_ROUTE, QUESTION_ROUTE, type Step } from './questions'

export interface EntrySearch {
  month: string
  year: string
}

/** Opens a question's or a category methodology's entry page. */
export function useGoToEntry() {
  const navigate = useNavigate()
  return (siteId: string, step: Step, search: EntrySearch, replace = false) => {
    const target = entryTarget(siteId, step)
    return target.to === METHODOLOGY_ROUTE
      ? navigate({ to: METHODOLOGY_ROUTE, params: target.params, search, replace })
      : navigate({ to: QUESTION_ROUTE, params: target.params, search, replace })
  }
}

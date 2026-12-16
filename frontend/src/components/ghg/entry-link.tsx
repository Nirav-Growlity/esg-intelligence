import { Link } from '@tanstack/react-router'
import type { ComponentProps } from 'react'

import { entryTarget, METHODOLOGY_ROUTE, QUESTION_ROUTE, type Step } from '@/lib/ghg/questions'

import type { EntrySearch } from '@/lib/ghg/use-go-to-entry'

/** A link to a question's or a category methodology's entry page. */
export function EntryLink({
  siteId,
  step,
  search,
  ...props
}: { siteId: string; step: Step; search: EntrySearch } & Omit<
  ComponentProps<'a'>,
  'href' | 'children'
> & { children?: React.ReactNode }) {
  const target = entryTarget(siteId, step)
  return target.to === METHODOLOGY_ROUTE ? (
    <Link to={METHODOLOGY_ROUTE} params={target.params} search={search} {...props} />
  ) : (
    <Link to={QUESTION_ROUTE} params={target.params} search={search} {...props} />
  )
}

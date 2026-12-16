import { useQuery, useQueryClient } from '@tanstack/react-query'

import {
  getApprovalsGhgPendingReviewQueryKey,
  getApprovalsGhgQueueQueryKey,
} from '@/api/generated/approvals/approvals'
import { ghgFormConfig } from '@/api/generated/ghg/ghg'
import { getSitesListQueryKey } from '@/api/generated/sites/sites'
import type { FormConfig } from '@/lib/ghg/form-engine'
import { isProtocol } from '@/lib/ghg/questions'

/** The question's form for the year, shared with the entry page's cache (`useFormConfig`),
 * asked only once a question is on screen. */
export function useQuestionForm(code: string | null, year: number) {
  return useQuery({
    queryKey: ['ghg-form', code, year, null, false],
    queryFn: async ({ signal }) => {
      const value = code ?? ''
      const out = await ghgFormConfig(
        isProtocol(value) ? 'ghgp' : 'defra',
        value,
        { year },
        { signal },
      )
      return {
        ...(out.form as object),
        emissionFactors: out.emissionFactors,
      } as unknown as FormConfig
    },
    enabled: code !== null,
    staleTime: 5 * 60_000,
  })
}

/** After a decision: the queue, the pending-review list and the Sites page's badge. */
export function useRefreshQueue() {
  const queryClient = useQueryClient()
  return () =>
    Promise.all(
      [
        getApprovalsGhgQueueQueryKey(),
        getApprovalsGhgPendingReviewQueryKey(),
        getSitesListQueryKey(),
      ].map((queryKey) => queryClient.invalidateQueries({ queryKey })),
    )
}

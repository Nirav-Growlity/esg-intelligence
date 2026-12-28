import { createFileRoute, redirect } from '@tanstack/react-router'

import { DraftSteps } from '@/components/factors/draft-steps'
import { FACTOR_STEPS, type FactorStep, parseFactorSearch } from '@/lib/factors'
import { requireGrant } from '@/lib/session'

const isStep = (step: string): step is FactorStep =>
  (FACTOR_STEPS as readonly string[]).includes(step)

export const Route = createFileRoute('/admin/emission-factors/$question/$step')({
  validateSearch: parseFactorSearch,
  beforeLoad: async ({ context, params, search }) => {
    await requireGrant(context.queryClient, 'emission_factors.view')
    if (!isStep(params.step)) {
      throw redirect({
        to: '/admin/emission-factors/$question',
        params: { question: params.question },
        search,
        replace: true,
      })
    }
  },
  component: DraftPage,
})

function DraftPage() {
  const { question, step } = Route.useParams()
  const { method, year } = Route.useSearch()
  return (
    <DraftSteps
      key={question}
      method={method}
      code={question}
      asked={year}
      step={isStep(step) ? step : 'edit'}
    />
  )
}

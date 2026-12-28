import { createFileRoute, useNavigate } from '@tanstack/react-router'

import { QuestionPage } from '@/components/factors/question-page'
import { parseFactorSearch } from '@/lib/factors'
import { requireGrant } from '@/lib/session'

export const Route = createFileRoute('/admin/emission-factors/$question/')({
  validateSearch: parseFactorSearch,
  beforeLoad: ({ context }) => requireGrant(context.queryClient, 'emission_factors.view'),
  component: QuestionFactorsPage,
})

function QuestionFactorsPage() {
  const { question } = Route.useParams()
  const navigate = useNavigate({ from: Route.fullPath })
  return (
    <QuestionPage
      key={question}
      code={question}
      search={Route.useSearch()}
      onSearch={(search) => void navigate({ search, replace: true, resetScroll: false })}
    />
  )
}

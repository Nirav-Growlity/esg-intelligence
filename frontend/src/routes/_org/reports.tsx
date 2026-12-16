import { createFileRoute, redirect } from '@tanstack/react-router'

import { ReportHub } from '@/components/reports/report-hub'
import { effectiveState } from '@/lib/access'
import { featuresQuery, useFeatures } from '@/lib/session'

/** `/reports`: the reports hub, behind the `reports` key (feature-access routes.ts:196). */
export const Route = createFileRoute('/_org/reports')({
  beforeLoad: async ({ context }) => {
    const features = await context.queryClient.query(featuresQuery)
    if (effectiveState(features, 'reports') !== 'enabled') {
      throw redirect({ to: '/feature-unavailable' })
    }
  },
  component: ReportsPage,
})

function ReportsPage() {
  return <ReportHub features={useFeatures()} />
}

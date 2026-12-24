import { createFileRoute } from '@tanstack/react-router'

import { LogoSection, OrgBlockSection } from '@/components/admin/org-block'
import { requireSection } from '@/lib/admin/guard'

export const Route = createFileRoute('/admin/organization/$orgId/details')({
  beforeLoad: ({ context }) => requireSection(context.queryClient, 'details'),
  component: CustomerDetails,
})

function CustomerDetails() {
  return (
    <div className="grid animate-reveal gap-8">
      <OrgBlockSection block="company" />
      <OrgBlockSection block="address" />
      <LogoSection />
    </div>
  )
}

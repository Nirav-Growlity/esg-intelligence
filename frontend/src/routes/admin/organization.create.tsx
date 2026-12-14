import { createFileRoute } from '@tanstack/react-router'
import { useTranslations } from 'use-intl'

import { OrgForm } from '@/components/org-form'
import { PageHeader } from '@/components/page-header'
import { requireGrant } from '@/lib/session'

export const Route = createFileRoute('/admin/organization/create')({
  beforeLoad: ({ context }) => requireGrant(context.queryClient, 'organizations.create'),
  component: CreateOrganizationPage,
})

function CreateOrganizationPage() {
  const t = useTranslations('admin.organizations')
  return (
    <>
      <PageHeader title={t('createTitle')} />
      <OrgForm />
    </>
  )
}

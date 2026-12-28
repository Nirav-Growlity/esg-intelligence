import { createFileRoute, Link, Outlet, useRouterState } from '@tanstack/react-router'
import { Building2 } from 'lucide-react'
import { useEffect } from 'react'
import { useTranslations } from 'use-intl'

import { ApiError } from '@/api/fetcher'
import { useOrgsDetail } from '@/api/generated/orgs/orgs'
import { CustomerEditorProvider } from '@/components/admin/customer-editor'
import { CustomerStrip, CustomerStripSkeleton } from '@/components/admin/customer-strip'
import { DeadEnd } from '@/components/dead-end'
import { Button, buttonVariants } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { customerAt } from '@/lib/admin/customers'
import { useRecentCustomers } from '@/lib/admin/recent'
import { errorMessage } from '@/lib/errors'
import { requireGrant } from '@/lib/session'

/** One organization and its sections (ADR 0039). Its address was the edit form's before. */
export const Route = createFileRoute('/admin/organization/$orgId')({
  beforeLoad: ({ context }) => requireGrant(context.queryClient, 'organizations.view'),
  component: CustomerPage,
})

function CustomerPage() {
  const { orgId } = Route.useParams()
  const org = useOrgsDetail(orgId)
  const section = useRouterState({
    select: (state) => customerAt(state.location.pathname)?.section ?? 'overview',
  })
  const openCustomer = useRecentCustomers((state) => state.open)
  const id = org.data?.id
  useEffect(() => {
    if (id) openCustomer(id)
  }, [id, openCustomer])

  if (org.isError && !org.data) {
    return <CustomerProblem error={org.error} onRetry={() => void org.refetch()} />
  }
  if (!org.data) {
    return (
      <>
        <CustomerStripSkeleton />
        <Skeleton aria-hidden className="h-64 w-full rounded-xl" />
      </>
    )
  }
  return (
    <CustomerEditorProvider key={org.data.id} org={org.data}>
      <CustomerStrip section={section} />
      <Outlet />
    </CustomerEditorProvider>
  )
}

function CustomerProblem({ error, onRetry }: { error: unknown; onRetry: () => void }) {
  const t = useTranslations('admin.customer')
  const tc = useTranslations('app.common')
  // A mistyped link has no valid id, which the server refuses instead of not finding it.
  const missing = error instanceof ApiError && [404, 422].includes(error.status)
  return missing ? (
    <DeadEnd
      icon={Building2}
      title={t('notFound')}
      body={t('notFoundBody')}
      action={
        <Link to="/admin/organization" className={buttonVariants()}>
          {t('backToList')}
        </Link>
      }
    />
  ) : (
    <DeadEnd
      icon={Building2}
      title={errorMessage(error, tc('loadFailed'))}
      action={<Button onClick={onRetry}>{t('tryAgain')}</Button>}
    />
  )
}

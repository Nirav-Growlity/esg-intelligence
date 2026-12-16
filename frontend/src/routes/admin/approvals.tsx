import { createFileRoute, redirect, useNavigate } from '@tanstack/react-router'
import { useTranslations } from 'use-intl'

import { AccessReview } from '@/components/approvals/access-review'
import { ChangeRequests } from '@/components/approvals/change-requests'
import { CountBadge } from '@/components/approvals/count-badge'
import { PageHeader } from '@/components/page-header'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { SUPER_ADMIN } from '@/lib/access'
import { usePendingCounts } from '@/lib/approvals/counts'
import { loadSession } from '@/lib/session'

interface Search {
  tab?: 'access'
  /** A change request to open, as the notification links it. */
  id?: string
}

/** The Super Admin's approvals: held staff changes and edit-access requests (approvals.md,
 * `/admin/approvals`). Everyone else sees the access-denied page. */
export const Route = createFileRoute('/admin/approvals')({
  validateSearch: (s): Search => ({
    tab: s.tab === 'access' ? 'access' : undefined,
    id: typeof s.id === 'string' && s.id ? s.id : undefined,
  }),
  beforeLoad: async ({ context }) => {
    const session = await loadSession(context.queryClient)
    if (session?.staff?.role !== SUPER_ADMIN) throw redirect({ to: '/admin/access-denied' })
  },
  component: ApprovalsPage,
})

function ApprovalsPage() {
  const t = useTranslations('approvals')
  const search = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const counts = usePendingCounts(true).data
  const tab = search.tab ?? 'changes'

  return (
    <>
      <PageHeader title={t('nav.approvals')} />
      <Tabs
        value={tab}
        onValueChange={(next) =>
          void navigate({ search: { tab: next === 'access' ? 'access' : undefined } })
        }
        className="mb-5"
      >
        <TabsList variant="line">
          <TabsTrigger value="changes" className="px-2">
            {t('changes.tab')}
            <CountBadge count={counts?.changes} />
          </TabsTrigger>
          <TabsTrigger value="access" className="px-2">
            {t('access.tab')}
            <CountBadge count={counts?.access} />
          </TabsTrigger>
        </TabsList>
      </Tabs>
      {tab === 'access' ? (
        <AccessReview />
      ) : (
        <ChangeRequests
          openId={search.id ?? null}
          onOpen={(id) =>
            void navigate({ search: (p) => ({ ...p, id: id ?? undefined }), replace: true })
          }
        />
      )}
    </>
  )
}

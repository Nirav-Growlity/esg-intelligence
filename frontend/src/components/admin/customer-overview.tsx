import { Link, useNavigate } from '@tanstack/react-router'
import { ArrowRight, MapPin } from 'lucide-react'
import type { ReactNode } from 'react'
import { useTranslations } from 'use-intl'

import { useApprovalsWaitingChanges } from '@/api/generated/approvals/approvals'
import { useSitesOfOrg } from '@/api/generated/sites/sites'
import { Breakable } from '@/components/admin/breakable'
import { useCustomer } from '@/components/admin/customer-context'
import { RequestRows } from '@/components/admin/customer-requests'
import { SiteChips } from '@/components/admin/customer-sites'
import { EmptyState } from '@/components/admin/empty-state'
import { Facts } from '@/components/admin/facts'
import { FeatureStateText } from '@/components/admin/feature-access'
import { EditButton } from '@/components/admin/org-block'
import { PageSection } from '@/components/admin/page-section'
import { RecentActivity } from '@/components/admin/recent-activity'
import { useCustomerRequests } from '@/components/admin/use-customer-requests'
import { useOrgFacts } from '@/components/admin/use-org-facts'
import { CountBadge } from '@/components/approvals/count-badge'
import { buttonVariants } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import {
  customerPath,
  type CustomerSection,
  customerSections,
  readsFeatures,
} from '@/lib/admin/customers'
import { limitedAreas } from '@/lib/admin/features'
import { ORG_BLOCKS } from '@/lib/admin/org-edits'
import { useOrgRow } from '@/lib/admin/orgs'
import { useSession } from '@/lib/session'
import { useSiteTypeLabel } from '@/lib/sites'

const SITES_SHOWN = 4
const ACTIVITY_SHOWN = 6

/** A customer at a glance: what waits, what changed lately, its sites and its plan. */
export function CustomerOverview() {
  const t = useTranslations('admin.customer')
  const { org, draft } = useCustomer()
  const { staff } = useSession()
  const navigate = useNavigate()
  const sections = customerSections({ role: staff?.role ?? '', grants: staff?.grants ?? [] })
  const requests = useCustomerRequests(org.id, { enabled: sections.includes('requests') })
  const row = useOrgRow(org.id)
  const subscription = useOrgFacts(ORG_BLOCKS.subscription)
  const limited = limitedAreas(draft.features.catalog ?? [], draft.features.states)

  return (
    <div className="grid animate-reveal items-start gap-x-10 gap-y-8 xl:grid-cols-[minmax(0,1fr)_20rem]">
      <div className="grid min-w-0 gap-8">
        {requests.waiting.length > 0 && (
          <PageSection
            title={t('sections.requests')}
            badge={<CountBadge count={requests.waiting.length} />}
          >
            <RequestRows items={requests.waiting} />
          </PageSection>
        )}
        {sections.includes('history') && (
          <PageSection
            title={t('activity')}
            actions={
              <SectionLink orgId={org.id} section="history">
                {t('sections.history')}
              </SectionLink>
            }
          >
            <RecentActivity
              orgId={org.id}
              count={ACTIVITY_SHOWN}
              onFilter={(log, patch) =>
                void navigate({
                  to: '/admin/organization/$orgId/history',
                  params: { orgId: org.id },
                  search: { ...patch, log: log === 'admin' ? 'admin' : undefined },
                })
              }
            />
          </PageSection>
        )}
        <SitesAtAGlance orgId={org.id} />
      </div>
      <div className="grid min-w-0 gap-8 md:max-xl:grid-cols-2 xl:gap-8">
        <PageSection
          title={t('blocks.subscription')}
          actions={
            <EditButton
              block="subscription"
              onEdit={() => void navigate({ to: customerPath(org.id, 'plan') })}
            />
          }
        >
          <Facts items={subscription} layout="side" />
        </PageSection>
        {readsFeatures(staff?.grants ?? []) && (
          <PageSection
            title={t('featureAccess')}
            actions={
              <SectionLink orgId={org.id} section="plan">
                {t('open')}
              </SectionLink>
            }
          >
            {!draft.features.catalog ? (
              <Skeleton className="h-5 w-40" />
            ) : limited.length ? (
              <ul className="grid gap-2.5 text-sm">
                {limited.map(({ key, label, state, on, total }) => (
                  <li key={key} className="flex items-center justify-between gap-4">
                    <span>{label}</span>
                    {state === 'enabled' ? (
                      <span className="whitespace-nowrap tabular-nums">
                        {t('features.nOf', { on, total })}
                      </span>
                    ) : (
                      <FeatureStateText state={state} />
                    )}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm">{t('features.allEnabled')}</p>
            )}
          </PageSection>
        )}
        <PageSection title={t('admin.title')}>
          <Facts
            layout="side"
            items={[
              { label: t('admin.name'), value: row?.adminName },
              {
                label: t('admin.email'),
                value: row?.adminEmail && <Breakable text={row.adminEmail} />,
              },
              { label: t('admin.mobile'), value: row?.adminMobile },
            ]}
          />
        </PageSection>
      </div>
    </div>
  )
}

function SectionLink({
  orgId,
  section,
  children,
}: {
  orgId: string
  section: CustomerSection
  children: ReactNode
}) {
  return (
    <Link
      to={customerPath(orgId, section)}
      className={buttonVariants({ variant: 'ghost', size: 'sm' })}
    >
      {children}
      <ArrowRight data-icon="inline-end" />
    </Link>
  )
}

function SitesAtAGlance({ orgId }: { orgId: string }) {
  const t = useTranslations('admin.customer')
  const tc = useTranslations('app.common')
  const sites = useSitesOfOrg(orgId)
  const waiting = useApprovalsWaitingChanges({ targetType: 'sites' })
  const typeLabel = useSiteTypeLabel()
  const rows = sites.data?.items ?? []
  return (
    <PageSection
      title={t('sections.sites')}
      actions={
        <SectionLink orgId={orgId} section="sites">
          {rows.length ? t('allSites', { count: rows.length }) : t('open')}
        </SectionLink>
      }
    >
      <div className="overflow-hidden rounded-xl border bg-card">
        {sites.isPending ? (
          <div aria-hidden className="grid gap-px">
            {Array.from({ length: SITES_SHOWN }, (_, i) => (
              <Skeleton key={i} className="h-12.5 rounded-none" />
            ))}
          </div>
        ) : sites.isError ? (
          <p role="alert" className="p-4 text-sm text-destructive">
            {tc('loadFailed')}
          </p>
        ) : !rows.length ? (
          <EmptyState icon={MapPin} title={t('sites.empty')} />
        ) : (
          <ul className="divide-y">
            {rows.slice(0, SITES_SHOWN).map((site) => (
              <li key={site.id} className="flex min-h-12 items-center gap-3 px-4 py-2 text-sm">
                <span className="min-w-0 flex-1">
                  <span className="block font-medium [overflow-wrap:anywhere]">{site.name}</span>
                  <span className="block text-xs text-muted-foreground">
                    {[site.siteCode, site.city].filter(Boolean).join(', ')}
                  </span>
                </span>
                <SiteChips site={site} waiting={waiting.data?.targetIds.includes(site.id)} />
                {site.type && (
                  <span className="hidden text-xs whitespace-nowrap text-muted-foreground sm:inline">
                    {typeLabel(site.type)}
                  </span>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>
    </PageSection>
  )
}

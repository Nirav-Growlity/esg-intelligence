import { Link, useNavigate } from '@tanstack/react-router'
import type { ReactNode } from 'react'
import { useTranslations } from 'use-intl'

import type { OrgRow } from '@/api/generated/model'
import { OrgMark } from '@/components/admin/org-mark'
import { useCustomerRequests } from '@/components/admin/use-customer-requests'
import { CountBadge } from '@/components/approvals/count-badge'
import {
  Combobox,
  ComboboxCollection,
  ComboboxContent,
  ComboboxEmpty,
  ComboboxGroup,
  ComboboxItem,
  ComboboxLabel,
  ComboboxList,
  ComboboxSearch,
  ComboboxTrigger,
} from '@/components/ui/combobox'
import { SidebarMenuSub, SidebarMenuSubItem, useSidebar } from '@/components/ui/sidebar'
import { SUPER_ADMIN } from '@/lib/access'
import { customerPath, type CustomerSection, customerSections } from '@/lib/admin/customers'
import { useSectionLabel } from '@/lib/admin/labels'
import { useAllOrgs } from '@/lib/admin/orgs'
import { useRecentCustomers } from '@/lib/admin/recent'
import { useSession } from '@/lib/session'
import { cn } from '@/lib/utils'

const LINK =
  'flex min-h-7 items-center gap-2 rounded-md px-2 py-1 text-sm text-sidebar-foreground transition-colors outline-none hover:bg-sidebar-accent focus-visible:ring-2 focus-visible:ring-sidebar-ring aria-[current=page]:bg-accent aria-[current=page]:font-medium aria-[current=page]:text-accent-foreground pointer-coarse:min-h-11'

/** The open customer folded out under Organizations: a switcher and its sections (ADR 0039).
 * Collapsed to icons, the sidebar shows none of it. */
export function CustomerNav({ org, section }: { org: OrgRow; section: CustomerSection | null }) {
  const { staff } = useSession()
  const { isMobile, setOpenMobile } = useSidebar()
  const sectionLabel = useSectionLabel()
  const isSuper = staff?.role === SUPER_ADMIN
  const requests = useCustomerRequests(org.id, { enabled: isSuper })
  const count: Partial<Record<CustomerSection, ReactNode>> = {
    sites: org.sitesCount,
    users: org.usersCount,
    requests: isSuper && requests.waiting.length > 0 && (
      <CountBadge count={requests.waiting.length} />
    ),
  }
  const close = () => isMobile && setOpenMobile(false)
  return (
    <SidebarMenuSub aria-label={org.companyName} className="mt-1 mr-0 animate-reveal pr-0">
      <SidebarMenuSubItem>
        <CustomerSwitcher org={org} section={section} onPicked={close} />
      </SidebarMenuSubItem>
      {customerSections({ role: staff?.role ?? '', grants: staff?.grants ?? [] }).map((name) => (
        <SidebarMenuSubItem key={name}>
          <Link
            to={customerPath(org.id, name)}
            // The overview's path starts every other one, so only an exact match is the page.
            activeOptions={{ exact: true, includeSearch: false }}
            aria-label={sectionLabel(name)}
            aria-current={name === section ? 'page' : undefined}
            onClick={close}
            className={LINK}
          >
            <span className="min-w-0 flex-1">{sectionLabel(name)}</span>
            {count[name] !== undefined && (
              <span className="text-xs text-muted-foreground tabular-nums">{count[name]}</span>
            )}
          </Link>
        </SidebarMenuSubItem>
      ))}
    </SidebarMenuSub>
  )
}

interface OrgGroup {
  value: 'recent' | 'rest'
  items: OrgRow[]
}

const matches = (org: OrgRow, query: string) =>
  `${org.companyName} ${org.orgCode}`.toLowerCase().includes(query.trim().toLowerCase())

/** Goes to the same section of another customer. */
function CustomerSwitcher({
  org,
  section,
  onPicked,
}: {
  org: OrgRow
  section: CustomerSection | null
  onPicked: () => void
}) {
  const t = useTranslations('admin.customer')
  const to = useTranslations('admin.organizations')
  const navigate = useNavigate()
  const all = useAllOrgs().data?.items ?? []
  const recentIds = useRecentCustomers((state) => state.recent)
  const recent = recentIds.flatMap((id) => all.find((row) => row.id === id) ?? [])
  const groups: OrgGroup[] = [
    { value: 'recent' as const, items: recent },
    { value: 'rest' as const, items: all.filter(({ id }) => !recentIds.includes(id)) },
  ].filter((group) => group.items.length > 0)
  return (
    <Combobox<OrgRow>
      autoHighlight
      items={groups}
      filter={matches}
      value={org}
      onValueChange={(next) => {
        if (!next) return
        onPicked()
        void navigate({ to: customerPath(next.id, section ?? 'overview') })
      }}
      itemToStringLabel={(row) => row.companyName}
      isItemEqualToValue={(a, b) => a.id === b.id}
    >
      <ComboboxTrigger
        aria-label={t('switch', { name: org.companyName })}
        title={org.companyName}
        className="mb-0.5 flex h-9 w-full items-center gap-2 rounded-lg border bg-card px-1.5 text-left text-sm font-medium shadow-xs transition-colors outline-none hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50 pointer-coarse:h-11"
      >
        <OrgMark name={org.companyName} logoUrl={org.logoUrl} size="sm" />
        <span className="min-w-0 flex-1 truncate">{org.companyName}</span>
      </ComboboxTrigger>
      <ComboboxContent className="w-80 max-w-[calc(100vw-2rem)]">
        <ComboboxSearch aria-label={to('searchLabel')} placeholder={to('searchLabel')} />
        <ComboboxEmpty>{to('emptySearch')}</ComboboxEmpty>
        <ComboboxList>
          {(group: OrgGroup, index: number) => (
            <ComboboxGroup
              key={group.value}
              items={group.items}
              className={cn(index > 0 && 'mt-1 border-t pt-1')}
            >
              <ComboboxLabel className={cn(group.value === 'rest' && 'sr-only')}>
                {group.value === 'recent' ? t('recent') : to('title')}
              </ComboboxLabel>
              <ComboboxCollection>
                {(row: OrgRow) => (
                  <ComboboxItem key={row.id} value={row}>
                    <OrgMark name={row.companyName} logoUrl={row.logoUrl} size="sm" />
                    <span className="min-w-0">
                      <span className="block [overflow-wrap:anywhere]">{row.companyName}</span>
                      <span className="block text-xs font-normal text-muted-foreground">
                        {row.orgCode}
                      </span>
                    </span>
                  </ComboboxItem>
                )}
              </ComboboxCollection>
            </ComboboxGroup>
          )}
        </ComboboxList>
      </ComboboxContent>
    </Combobox>
  )
}

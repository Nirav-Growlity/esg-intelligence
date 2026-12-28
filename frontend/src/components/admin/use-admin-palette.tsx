import { useState } from 'react'
import { useTranslations } from 'use-intl'

import { useAccountsUsers } from '@/api/generated/accounts/accounts'
import type { OrgRow } from '@/api/generated/model'
import { OrgMark } from '@/components/admin/org-mark'
import type { PaletteExtras, PaletteGroup } from '@/components/command-palette'
import { PersonAvatar } from '@/components/person-avatar'
import { customerPath } from '@/lib/admin/customers'
import { useAllOrgs } from '@/lib/admin/orgs'
import { useRecentCustomers } from '@/lib/admin/recent'
import { useCountryName } from '@/lib/geo'
import { useSession } from '@/lib/session'
import { useDebounced } from '@/lib/use-debounced'

/** Two letters find a user; one would ask the server for almost everyone. */
const MIN_USER_QUERY = 2
const USERS_SHOWN = '25'

/** Organizations and users for Ctrl K, as far as this person may read them (ADR 0039). */
export function useAdminPalette(): PaletteExtras {
  const t = useTranslations('admin.search')
  const to = useTranslations('admin.organizations')
  const tu = useTranslations('admin.users')
  const tr = useTranslations('admin.customer')
  const countryName = useCountryName()
  const grants = useSession().staff?.grants ?? []
  const readsOrgs = grants.includes('organizations.view')
  const readsUsers = grants.includes('users.view')
  const [query, setQuery] = useState('')
  const typed = query.trim()
  const settled = useDebounced(typed)
  const orgs = useAllOrgs().data?.items ?? []
  const recentIds = useRecentCustomers((state) => state.recent)

  const asks = readsUsers && settled.length >= MIN_USER_QUERY
  const users = useAccountsUsers(
    { search: settled, page: 1, pageSize: USERS_SHOWN },
    { query: { enabled: asks } },
  )

  const orgLink = (org: OrgRow) => ({
    id: org.id,
    to: customerPath(org.id),
    label: org.companyName,
    detail: [org.orgCode, org.city, org.country && countryName(org.country)]
      .filter(Boolean)
      .join(', '),
    mark: <OrgMark name={org.companyName} logoUrl={org.logoUrl} size="sm" />,
  })
  const groups: PaletteGroup[] = typed
    ? [
        { value: to('title'), items: orgs.map(orgLink) },
        {
          value: tu('title'),
          items: (asks ? (users.data?.items ?? []) : []).map((user) => ({
            id: user.id,
            // Staff who can't open organizations still find the user in the list.
            to: readsOrgs && user.orgId ? customerPath(user.orgId, 'users') : '/admin/user',
            label: user.name,
            detail: [user.email, user.companyName].filter(Boolean).join(', '),
            mark: <PersonAvatar name={user.name} size="sm" />,
          })),
        },
      ]
    : [
        {
          value: tr('recent'),
          items: recentIds.flatMap((id) => orgs.find((org) => org.id === id) ?? []).map(orgLink),
        },
      ]
  return {
    groups: groups.filter((group) => group.items.length > 0),
    placeholder: t(
      readsOrgs && readsUsers
        ? 'all'
        : readsOrgs
          ? 'organizations'
          : readsUsers
            ? 'users'
            : 'pages',
    ),
    onQuery: setQuery,
    searching:
      readsUsers && typed.length >= MIN_USER_QUERY && (settled !== typed || users.isFetching),
  }
}

import { Link } from '@tanstack/react-router'
import { ChevronRight } from 'lucide-react'
import { useTranslations } from 'use-intl'

import type { PlatformUserRow } from '@/api/generated/model'
import { Breakable } from '@/components/admin/breakable'
import { PersonAvatar } from '@/components/person-avatar'
import { StatusBadge } from '@/components/users'
import { type AccessEdits, accessWith, PERMISSION_KEYS } from '@/lib/admin/permissions'

/** The staff one under the other, where the grid has no room; each opens their own access. */
export function PeopleList({
  people,
  edits,
  changed,
}: {
  people: PlatformUserRow[]
  edits: AccessEdits
  changed: string[]
}) {
  const t = useTranslations('admin.roleManagement')
  const tr = useTranslations('app.roles')
  const tn = useTranslations('admin.customer.save')
  return (
    <ul className="divide-y overflow-hidden rounded-xl border bg-card">
      {people.map((person) => {
        const count = accessWith(person, edits).filter((key) =>
          PERMISSION_KEYS.includes(key),
        ).length
        return (
          <li key={person.id}>
            <Link
              to="/admin/role-management"
              search={{ person: person.id }}
              className="flex items-center gap-3 px-3 py-2.5 transition-colors outline-none hover:bg-muted/50 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:ring-inset"
            >
              <span className="relative">
                <PersonAvatar name={person.name} />
                {changed.includes(person.id) && (
                  <span
                    role="img"
                    aria-label={tn('region')}
                    className="absolute -top-0.5 -right-0.5 size-2.5 rounded-full border-2 border-card bg-primary"
                  />
                )}
              </span>
              <span className="grid min-w-0 flex-1">
                <span className="flex flex-wrap items-center gap-x-2 text-sm font-medium [overflow-wrap:anywhere]">
                  {person.name}
                  {person.status === 'invited' && <StatusBadge row={person} />}
                </span>
                <span className="text-xs text-muted-foreground">
                  <Breakable text={person.email} />
                </span>
              </span>
              <span className="grid shrink-0 justify-items-end text-xs">
                {tr(person.role as 'admin')}
                <span className="text-muted-foreground tabular-nums">
                  {count === PERMISSION_KEYS.length
                    ? t('allAccess')
                    : t('nOf', { count, total: PERMISSION_KEYS.length })}
                </span>
              </span>
              <ChevronRight aria-hidden className="size-4 shrink-0 text-muted-foreground" />
            </Link>
          </li>
        )
      })}
    </ul>
  )
}

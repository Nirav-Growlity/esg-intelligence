import { type ReactNode, useId } from 'react'
import { useTranslations } from 'use-intl'

import type { PlatformUserRow } from '@/api/generated/model'
import { Breakable } from '@/components/admin/breakable'
import { PersonAvatar } from '@/components/person-avatar'
import { Badge } from '@/components/ui/badge'
import { StatusBadge } from '@/components/users'
import { type AccessEdits, accessWith, PERMISSION_KEYS } from '@/lib/admin/permissions'

import { PermissionChecklist } from './permission-checklist'

/** One person: who they are, what can be done with their account, and their access. */
export function PersonAccess({
  person,
  edits,
  onSet,
  readOnly,
  actions,
}: {
  person: PlatformUserRow
  edits: AccessEdits
  /** Left out when their access can't be changed from here. */
  onSet?: (personId: string, permissions: readonly string[], on: boolean) => void
  readOnly: boolean
  actions: ReactNode
}) {
  const t = useTranslations('admin.roleManagement')
  const tr = useTranslations('app.roles')
  const access = accessWith(person, edits)
  const headingId = useId()
  return (
    <section aria-labelledby={headingId} className="grid content-start gap-5">
      <div className="flex items-start gap-3">
        <PersonAvatar name={person.name} />
        <div className="grid min-w-0 flex-1 gap-1">
          <h2 id={headingId} className="text-base font-medium [overflow-wrap:anywhere]">
            {person.name}
          </h2>
          <p className="text-sm text-muted-foreground">
            <Breakable text={person.email} />
          </p>
          <div className="mt-1 flex flex-wrap gap-1.5">
            <Badge variant="secondary">{tr(person.role as 'admin')}</Badge>
            {person.status === 'invited' && <StatusBadge row={person} />}
            {readOnly && <Badge variant="outline">{t('readOnly')}</Badge>}
          </div>
        </div>
        <div className="flex shrink-0 items-center">{actions}</div>
      </div>
      <p className="text-sm text-muted-foreground tabular-nums">
        {t('selected', {
          count: access.filter((key) => PERMISSION_KEYS.includes(key)).length,
          total: PERMISSION_KEYS.length,
        })}
      </p>
      <PermissionChecklist
        value={access}
        saved={person.permissions}
        onSet={onSet && ((permissions, on) => onSet(person.id, permissions, on))}
      />
    </section>
  )
}

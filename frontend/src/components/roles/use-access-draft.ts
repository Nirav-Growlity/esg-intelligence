import { useCallback, useState } from 'react'
import { useTranslations } from 'use-intl'

import type { PlatformUserRow } from '@/api/generated/model'
import { useRolesSetPermissions } from '@/api/generated/roles/roles'
import {
  accessChanges,
  accessWith,
  editAccess,
  settleAccess,
  type AccessEdits,
} from '@/lib/admin/permissions'
import { errorMessage } from '@/lib/errors'

import { useRefreshStaff } from './use-refresh-staff'

export interface NotSaved {
  id: string
  name: string
  message: string
}

/** Everyone's unsaved access in one place. Each person is saved by their own operation, so some
 * can be refused while others go through: those keep their edits. */
export function useAccessDraft(people: PlatformUserRow[]) {
  const tc = useTranslations('app.common')
  const [edits, setEdits] = useState<AccessEdits>({})
  const [notSaved, setNotSaved] = useState<NotSaved[]>([])
  const [saving, setSaving] = useState(false)
  const setAccess = useRolesSetPermissions()
  const refresh = useRefreshStaff()

  const changes = accessChanges(people, edits)
  const changed = changes.map(({ person }) => person.id)

  const set = useCallback((personId: string, permissions: readonly string[], on: boolean) => {
    setNotSaved((now) => now.filter(({ id }) => id !== personId))
    setEdits((now) => editAccess(now, personId, permissions, on))
  }, [])

  const save = async (): Promise<NotSaved[]> => {
    const saved: string[] = []
    const refused: NotSaved[] = []
    setSaving(true)
    setNotSaved([])
    for (const { person } of changes) {
      try {
        const permissions = accessWith(person, edits)
        await setAccess.mutateAsync({ data: { userId: person.id, permissions } })
        saved.push(person.id)
      } catch (error) {
        const message = errorMessage(error, tc('somethingWrong'))
        refused.push({ id: person.id, name: person.name, message })
      }
    }
    // The new access is in before the edits over it go, so no box flashes back.
    await refresh()
    setEdits((now) => saved.reduce((left, id) => settleAccess(left, edits, id), now))
    setNotSaved(refused)
    setSaving(false)
    return refused
  }

  return {
    edits,
    changes,
    changed,
    count: changes.reduce((sum, c) => sum + c.granted.length + c.removed.length, 0),
    set,
    save,
    saving,
    notSaved,
    reset: () => {
      setEdits({})
      setNotSaved([])
    },
  }
}

export type AccessDraft = ReturnType<typeof useAccessDraft>

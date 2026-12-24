import type { PlatformUserRow } from '@/api/generated/model'

/** Grouped by the area of the admin panel each permission opens (permissions.md). */
export const PERMISSION_GROUPS = [
  { key: 'general', permissions: ['dashboard.view'] },
  {
    key: 'organizations',
    permissions: [
      'organizations.view',
      'organizations.create',
      'organizations.update',
      'organizations.delete',
      'organizations.context_switch',
    ],
  },
  { key: 'users', permissions: ['users.view', 'users.create', 'users.update', 'users.delete'] },
  {
    key: 'content',
    permissions: [
      'attachments.view',
      'resources.view',
      'materiality_assessment.view',
      'materiality_assessment.manage',
      'supplier_assessment.view',
      'supplier_assessment.manage',
      'emission_factors.view',
      'emission_factors.manage',
      'emission_factors.approve',
      'question_builder.view',
    ],
  },
  { key: 'logs', permissions: ['audit_logs.view', 'admin_logs.view'] },
  {
    key: 'platform',
    permissions: [
      'ai_settings.view',
      'duckdb_analytics.view',
      'role_management.view',
      'role_management.manage',
    ],
  },
] as const

export type PermissionGroup = (typeof PERMISSION_GROUPS)[number]

export const PERMISSION_KEYS: string[] = PERMISSION_GROUPS.flatMap((g) => [...g.permissions])

/** What a new Admin User starts with (accounts/staff.py, DEFAULT_GRANTS). */
export const ADMIN_USER_DEFAULTS = [
  'dashboard.view',
  'organizations.view',
  'organizations.update',
  'organizations.context_switch',
  'users.view',
]

/** Where a permission's name is in the messages, whose keys can't hold a dot. */
export const permissionKey = (permission: string) =>
  `permissions.${permission.replace('.', '__')}` as 'permissions.users__view'

export type StaffAccess = Pick<PlatformUserRow, 'id' | 'name' | 'permissions'>

/** What the Super Admin wants for each person, only where they touched it. Kept as wishes
 * instead of whole lists, so access another Super Admin changes meanwhile stays changed. */
export type AccessEdits = Readonly<Partial<Record<string, Readonly<Record<string, boolean>>>>>

export function editAccess(
  edits: AccessEdits,
  personId: string,
  permissions: readonly string[],
  on: boolean,
): AccessEdits {
  const wanted = Object.fromEntries(permissions.map((permission) => [permission, on]))
  return { ...edits, [personId]: { ...edits[personId], ...wanted } }
}

/** A person's permissions with the edits applied: what the grid shows and what gets saved. */
export function accessWith(person: StaffAccess, edits: AccessEdits): string[] {
  const wanted = Object.entries(edits[person.id] ?? {})
  const off = new Set(wanted.filter(([, on]) => !on).map(([permission]) => permission))
  const on = wanted.filter(([, yes]) => yes).map(([permission]) => permission)
  return [...new Set([...person.permissions.filter((p) => !off.has(p)), ...on])]
}

/** The edits left after saving `sent` for one person. One made while it was saving stays. */
export function settleAccess(edits: AccessEdits, sent: AccessEdits, personId: string): AccessEdits {
  const left = Object.entries(edits[personId] ?? {}).filter(
    ([permission, on]) => sent[personId]?.[permission] !== on,
  )
  return { ...edits, [personId]: Object.fromEntries(left) }
}

export interface AccessChange<Person extends StaffAccess = StaffAccess> {
  person: Person
  granted: string[]
  removed: string[]
}

/** The people whose access would change, in the order of the page. */
export function accessChanges<Person extends StaffAccess>(
  people: readonly Person[],
  edits: AccessEdits,
): AccessChange<Person>[] {
  return people
    .filter(({ id }) => edits[id])
    .map((person) => {
      const after = accessWith(person, edits)
      const changed = PERMISSION_KEYS.filter(
        (key) => after.includes(key) !== person.permissions.includes(key),
      )
      return {
        person,
        granted: changed.filter((key) => after.includes(key)),
        removed: changed.filter((key) => !after.includes(key)),
      }
    })
    .filter(({ granted, removed }) => granted.length + removed.length > 0)
}

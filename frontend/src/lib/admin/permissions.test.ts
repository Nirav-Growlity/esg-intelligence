import { describe, expect, it } from 'vitest'

import {
  accessChanges,
  accessWith,
  editAccess,
  type AccessEdits,
  permissionKey,
  settleAccess,
  type StaffAccess,
} from './permissions'

const teo: StaffAccess = { id: 'teo', name: 'Teo', permissions: ['dashboard.view', 'users.view'] }
const ines: StaffAccess = { id: 'ines', name: 'Ines', permissions: ['dashboard.view'] }

describe('editAccess and accessChanges', () => {
  it('lists what each person gains and loses, in the order of the grid', () => {
    let edits: AccessEdits = {}
    edits = editAccess(edits, 'ines', ['users.view', 'organizations.view'], true)
    edits = editAccess(edits, 'teo', ['dashboard.view'], false)
    expect(accessChanges([teo, ines], edits)).toEqual([
      { person: teo, granted: [], removed: ['dashboard.view'] },
      { person: ines, granted: ['organizations.view', 'users.view'], removed: [] },
    ])
  })

  it('counts nothing once a permission is back where it was', () => {
    const there = editAccess({}, 'teo', ['users.create'], true)
    const back = editAccess(there, 'teo', ['users.create'], false)
    expect(accessChanges([teo], back)).toEqual([])
  })

  it('forgets edits of someone who is no longer staff', () => {
    expect(accessChanges([ines], editAccess({}, 'teo', ['users.view'], false))).toEqual([])
  })

  it('drops an edit someone else saved in the meantime and keeps the rest', () => {
    const edits = editAccess({}, 'teo', ['users.create', 'users.update'], true)
    const fresh = { ...teo, permissions: [...teo.permissions, 'users.create', 'audit_logs.view'] }
    expect(accessChanges([fresh], edits)).toEqual([
      { person: fresh, granted: ['users.update'], removed: [] },
    ])
    expect(accessWith(fresh, edits)).toEqual([
      'dashboard.view',
      'users.view',
      'users.create',
      'audit_logs.view',
      'users.update',
    ])
  })
})

describe('settleAccess', () => {
  it('forgets what was saved for one person and keeps later edits and other people', () => {
    let sent = editAccess({}, 'teo', ['users.create', 'users.update'], true)
    sent = editAccess(sent, 'ines', ['users.view'], true)
    const later = editAccess(sent, 'teo', ['users.update'], false)
    const left = settleAccess(later, sent, 'teo')
    expect(left.teo).toEqual({ 'users.update': false })
    expect(left.ines).toEqual({ 'users.view': true })
  })
})

describe('accessWith', () => {
  it('is the saved list without edits, so nothing unknown to this page gets lost', () => {
    const odd = { ...teo, permissions: ['dashboard.view', 'something.new'] }
    expect(accessWith(odd, {})).toEqual(['dashboard.view', 'something.new'])
    expect(accessWith(odd, editAccess({}, 'teo', ['dashboard.view'], false))).toEqual([
      'something.new',
    ])
  })
})

describe('permissionKey', () => {
  it('names the message of a permission', () => {
    expect(permissionKey('organizations.context_switch')).toBe(
      'permissions.organizations__context_switch',
    )
  })
})

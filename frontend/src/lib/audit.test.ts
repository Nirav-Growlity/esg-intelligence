import type { LogRow } from '@/api/generated/model'

import {
  actionLabelKey,
  activeQuickView,
  applyQuickView,
  groupRows,
  parseAuditSearch,
  presetRange,
} from './audit'

describe('parseAuditSearch', () => {
  it('keeps known filters under their API names and drops empty or unknown ones', () => {
    expect(
      parseAuditSearch({
        q: 'acme',
        module: 'auth',
        action: ['delete', ''],
        page: '3',
        objectId: '',
        platformOnly: true,
        junk: 'x',
      }),
    ).toEqual({ q: 'acme', module: ['auth'], action: ['delete'], page: 3, platformOnly: true })
  })

  it('ignores a page below 2, which is the first page', () => {
    expect(parseAuditSearch({ page: '1' })).toEqual({})
    expect(parseAuditSearch({ page: '-4' })).toEqual({})
  })
})

describe('presetRange', () => {
  const today = '2026-12-14'

  it('gives plain dates, both ends included', () => {
    expect(presetRange('today', today)).toEqual({ from: '2026-12-14', to: '2026-12-14' })
    expect(presetRange('yesterday', today)).toEqual({ from: '2026-12-13', to: '2026-12-13' })
    expect(presetRange('last7Days', today)).toEqual({ from: '2026-12-08', to: '2026-12-14' })
    expect(presetRange('thisMonth', today)).toEqual({ from: '2026-12-01', to: '2026-12-14' })
  })

  it('uses April to March financial years', () => {
    expect(presetRange('thisFY', today)).toEqual({ from: '2026-04-01', to: '2026-12-14' })
    expect(presetRange('lastFY', today)).toEqual({ from: '2025-04-01', to: '2026-03-31' })
    expect(presetRange('thisFY', '2027-02-01')).toEqual({ from: '2026-04-01', to: '2027-02-01' })
  })

  it('clears both ends for all time', () => {
    expect(presetRange('allTime', today)).toEqual({ from: undefined, to: undefined })
  })
})

describe('quick views', () => {
  it('keeps only the dates when showing all activity', () => {
    const search = { from: '2026-01-01', to: '2026-01-31', module: ['auth'], q: 'x', page: 2 }
    expect(applyQuickView('all', search)).toEqual({ from: '2026-01-01', to: '2026-01-31' })
  })

  it('sets the one filter a view stands for, and recognises it', () => {
    const mine = applyQuickView('mine', { to: '2026-01-31' })
    expect(mine).toEqual({ to: '2026-01-31', actorId: ['me'] })
    expect(activeQuickView(mine)).toBe('mine')
    expect(activeQuickView(applyQuickView('deletes', {}))).toBe('deletes')
    expect(activeQuickView({ action: ['delete'], module: ['auth'] })).toBeNull()
    expect(activeQuickView({})).toBe('all')
  })
})

function row(id: string, requestId: string, source = 'web'): LogRow {
  return {
    id,
    requestId,
    source,
    action: 'update',
    actionAt: '2026-12-14T10:00:00Z',
    archiveId: null,
    actorId: null,
    actorName: 'Asha',
    actorRole: 'org_admin',
    changedFields: null,
    impersonatedBy: null,
    impersonatorName: null,
    agentName: null,
    impersonatorRole: null,
    module: 'org_users',
    objectId: null,
    objectType: 'users',
    orgId: null,
    orgName: null,
    periodStart: null,
    quesCode: '',
    quesLabel: null,
    siteId: null,
    siteName: null,
    summary: `row ${id}`,
  }
}

describe('groupRows', () => {
  it('folds neighbouring rows saved by the same request into one group', () => {
    const groups = groupRows([row('1', 'a'), row('2', 'a'), row('3', 'b'), row('4', 'a')])

    expect(groups.map((g) => g.rows.map((r) => r.id))).toEqual([['1', '2'], ['3'], ['4']])
  })

  it('does not fold rows without a request id', () => {
    expect(groupRows([row('1', ''), row('2', '')])).toHaveLength(2)
  })
})

describe('actionLabelKey', () => {
  it('merges old and new action strings that mean the same', () => {
    expect(actionLabelKey('insert')).toBe('Added')
    expect(actionLabelKey('create')).toBe('Added')
    expect(actionLabelKey('impersonate_start')).toBe('Started login as')
  })

  it('makes an unknown action readable', () => {
    expect(actionLabelKey('some_new_thing')).toBe('Some new thing')
  })
})

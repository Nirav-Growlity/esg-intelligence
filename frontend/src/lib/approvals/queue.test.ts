import type { QueueItem } from '@/api/generated/model'

import {
  canDecideAll,
  countByStatus,
  decisionEntries,
  emissionTotal,
  isSelectable,
  itemKey,
  matchesFilters,
  methodologies,
  pageCount,
  pageItems,
  questionGroups,
  queueMonth,
  queueYear,
  scopeLabel,
  scopeOptions,
  selectionState,
  sharedStatus,
  toggleAll,
  toggleOne,
} from './queue'

function item(overrides: Partial<QueueItem> = {}): QueueItem {
  const status = overrides.approvalStatus ?? 'review'
  const decidable = status === 'review' || status === 'rejected'
  return {
    approvalComment: null,
    approvalStatus: status,
    approvedAt: null,
    approvedBy: null,
    canApprove: decidable,
    canReject: decidable,
    createdAt: '2026-03-02T10:00:00Z',
    emission: '1.5',
    hasFile: false,
    id: 'e1',
    info: {},
    methodology: null,
    month: 3,
    questionCode: 'Q1',
    scope: '1',
    siteId: 's1',
    siteName: 'Plant',
    sourceTable: 'entries',
    updatedBy: null,
    year: 2026,
    ...overrides,
  }
}

describe('selection', () => {
  const review = item({ id: 'a', approvalStatus: 'review' })
  const rejected = item({ id: 'b', approvalStatus: 'rejected' })
  const approved = item({ id: 'c', approvalStatus: 'approved' })
  const rows = [review, rejected, approved]

  it('lets only rows in review or rejected be picked', () => {
    expect(rows.map(isSelectable)).toEqual([true, true, false])
    expect(toggleOne(new Set(), approved, true).size).toBe(0)
    expect([...toggleOne(new Set(), rejected, true)]).toEqual([itemKey(rejected)])
  })

  it('selects every selectable row with the header box, then clears them', () => {
    const all = toggleAll(new Set(), rows)
    expect([...all].sort()).toEqual([itemKey(review), itemKey(rejected)].sort())
    expect(selectionState(all, rows)).toBe('all')
    expect(toggleAll(all, rows).size).toBe(0)
  })

  it('completes a partial selection before clearing it', () => {
    const some = toggleOne(new Set(), review, true)
    expect(selectionState(some, rows)).toBe('some')
    expect(selectionState(toggleAll(some, rows), rows)).toBe('all')
  })

  it('keeps picks of other questions when toggling this one', () => {
    const other = 'entries:elsewhere'
    expect(toggleAll(new Set([other]), rows).has(other)).toBe(true)
  })

  it('opens a bulk decision only when every picked row allows it', () => {
    expect(canDecideAll([review, rejected], 'approve')).toBe(true)
    expect(canDecideAll([review, approved], 'reject')).toBe(false)
    expect(canDecideAll([], 'approve')).toBe(false)
  })

  it('sends each row with the status the screen saw', () => {
    expect(decisionEntries([rejected])).toEqual([
      { sourceTable: 'entries', entryId: 'b', status: 'rejected' },
    ])
  })
})

describe('filters and groups', () => {
  it('reads the scope number from any stored form', () => {
    expect(scopeLabel('1')).toBe('Scope 1')
    expect(scopeLabel('3-ghg')).toBe('Scope 3')
    expect(scopeLabel(null)).toBe('Other emissions')
  })

  it('offers Scope 3 per method only when the org has it', () => {
    expect(scopeOptions({ defra: false, protocol: true })).toEqual([
      'Scope 1',
      'Scope 2',
      'scope3_protocol',
    ])
  })

  it('tells the two Scope 3 families apart by table', () => {
    const defra = item({ scope: '3', questionCode: 'Q16' })
    const protocol = item({
      scope: '3-ghg',
      questionCode: 'C1',
      sourceTable: 'ghg_protocol_entries',
    })
    expect(matchesFilters(defra, 'scope3_defra', 'review')).toBe(true)
    expect(matchesFilters(protocol, 'scope3_defra', 'review')).toBe(false)
    expect(matchesFilters(protocol, 'scope3_protocol', 'review')).toBe(true)
    expect(matchesFilters(protocol, 'scope3_protocol', 'approved')).toBe(false)
  })

  it('orders questions by code as text, as today (Q10 before Q2)', () => {
    const groups = questionGroups([
      item({ id: '1', questionCode: 'Q2' }),
      item({ id: '2', questionCode: 'Q10' }),
      item({ id: '3', questionCode: 'Q2' }),
    ])
    expect(groups.map((g) => [g.code, g.items.length])).toEqual([
      ['Q10', 1],
      ['Q2', 2],
    ])
  })

  it('lists the methodologies of a category only', () => {
    const [group] = questionGroups([
      item({ id: '1', questionCode: 'C1', sourceTable: 'ghg_protocol_entries', methodology: 'm1' }),
      item({ id: '2', questionCode: 'C1', sourceTable: 'ghg_protocol_entries', methodology: 'm1' }),
      item({ id: '3', questionCode: 'C1', sourceTable: 'ghg_protocol_entries', methodology: 'm2' }),
    ])
    expect(methodologies(group)).toEqual(['m1', 'm2'])
    expect(methodologies(questionGroups([item()])[0])).toEqual([])
  })
})

describe('totals and pages', () => {
  it('counts rows per status', () => {
    expect(
      countByStatus([
        item({ approvalStatus: 'review' }),
        item({ approvalStatus: 'rejected' }),
        item({ approvalStatus: 'rejected' }),
      ]),
    ).toEqual({ review: 1, approved: 0, rejected: 2 })
  })

  it('sums emissions, or shows none when a row has none', () => {
    expect(emissionTotal([item({ emission: '1.5' }), item({ emission: '2.25' })])).toBe(3.75)
    expect(emissionTotal([item({ emission: null })])).toBeNull()
  })

  it('names one status for the question, or none when they differ', () => {
    expect(sharedStatus([item(), item()])).toBe('review')
    expect(sharedStatus([item(), item({ approvalStatus: 'approved' })])).toBeNull()
  })

  it('shows 15 rows a page', () => {
    const rows = Array.from({ length: 31 }, (_, i) => i)
    expect(pageCount(rows.length)).toBe(3)
    expect(pageCount(0)).toBe(1)
    expect(pageItems(rows, 3)).toEqual([30])
  })

  it('opens a year from 2015 to this year, else this year', () => {
    expect(queueYear('2014', 2026)).toBe(2026)
    expect(queueYear('2020', 2026)).toBe(2020)
    expect(queueYear(undefined, 2026)).toBe(2026)
    expect(queueMonth('13')).toBeNull()
    expect(queueMonth('4')).toBe(4)
  })
})

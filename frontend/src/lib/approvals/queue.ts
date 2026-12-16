/** The org admin's GHG approval queue as today's screen shapes it (GhgApprovalQueue.tsx):
 * filters, question groups, totals, selection and pages. The server sends one year of one
 * site's rows; everything here runs on that list. */
import type { QueueItem } from '@/api/generated/model'

export const PAGE_SIZE = 15
export const MAX_REASON = 1000
export const FIRST_YEAR = 2015

export type ScopeFilter = 'Scope 1' | 'Scope 2' | 'scope3_defra' | 'scope3_protocol'
export type StatusFilter = 'review' | 'approved' | 'rejected'
export type Decision = 'approve' | 'reject'

export const PROTOCOL_TABLE = 'ghg_protocol_entries'

export const itemKey = (item: Pick<QueueItem, 'sourceTable' | 'id'>) =>
  `${item.sourceTable}:${item.id}`

/** "Scope 1" from the stored scope ("1", "3-ghg", "Scope 2", ...). */
export function scopeLabel(value: string | null): string {
  const number = value?.match(/\d+/)?.[0]
  return number ? `Scope ${number}` : value || 'Other emissions'
}

/** The scope filter's choices: Scope 3 by each method only when the org has it. */
export function scopeOptions(features: { defra: boolean; protocol: boolean }): ScopeFilter[] {
  return [
    'Scope 1',
    'Scope 2',
    ...(features.defra ? (['scope3_defra'] as const) : []),
    ...(features.protocol ? (['scope3_protocol'] as const) : []),
  ]
}

export function matchesFilters(item: QueueItem, scope: ScopeFilter, status: StatusFilter): boolean {
  if (item.approvalStatus !== status) return false
  if (scopeLabel(item.scope) !== (scope.startsWith('scope3_') ? 'Scope 3' : scope)) return false
  if (scope === 'scope3_defra') return item.sourceTable !== PROTOCOL_TABLE
  if (scope === 'scope3_protocol') return item.sourceTable === PROTOCOL_TABLE
  return true
}

export interface QuestionGroup {
  key: string
  scope: string
  code: string
  sourceTable: string
  items: QueueItem[]
}

/** One group per question (and family), in today's order: scope, code, family, compared as
 * text, so Q10 sorts before Q2. */
export function questionGroups(items: readonly QueueItem[]): QuestionGroup[] {
  const groups = new Map<string, QuestionGroup>()
  for (const item of items) {
    const key = `${item.scope || 'Other'}:${item.questionCode}:${item.sourceTable}`
    const group = groups.get(key)
    if (group) group.items.push(item)
    else {
      groups.set(key, {
        key,
        scope: scopeLabel(item.scope),
        code: item.questionCode,
        sourceTable: item.sourceTable,
        items: [item],
      })
    }
  }
  return [...groups.values()].sort(
    (a, b) =>
      a.scope.localeCompare(b.scope) ||
      a.code.localeCompare(b.code) ||
      a.sourceTable.localeCompare(b.sourceTable),
  )
}

/** The methodologies the question's rows use, in first-seen order (protocol rows only). */
export function methodologies(group: QuestionGroup | null): string[] {
  if (!group || group.sourceTable !== PROTOCOL_TABLE) return []
  return [...new Set(group.items.flatMap((i) => (i.methodology ? [i.methodology] : [])))]
}

export function inMethodology(item: QueueItem, methodology: string): boolean {
  return methodology === 'all' || item.methodology === methodology
}

export interface Counts {
  review: number
  approved: number
  rejected: number
}

export function countByStatus(items: readonly QueueItem[]): Counts {
  const counts: Counts = { review: 0, approved: 0, rejected: 0 }
  for (const item of items) {
    const status = item.approvalStatus
    if (status === 'review' || status === 'approved' || status === 'rejected') counts[status] += 1
  }
  return counts
}

/** Only rows in review or rejected can be picked: an approved row is done. */
export const isSelectable = (item: QueueItem) => item.canApprove || item.canReject

/** The header checkbox: selects every selectable row of the question, across pages, or clears
 * them when all are already selected. Other rows keep their state. */
export function toggleAll(selected: ReadonlySet<string>, items: readonly QueueItem[]): Set<string> {
  const selectable = items.filter(isSelectable)
  const all = selectable.length > 0 && selectable.every((i) => selected.has(itemKey(i)))
  const next = new Set(selected)
  for (const item of selectable) {
    if (all) next.delete(itemKey(item))
    else next.add(itemKey(item))
  }
  return next
}

export function toggleOne(
  selected: ReadonlySet<string>,
  item: QueueItem,
  checked: boolean,
): Set<string> {
  const next = new Set(selected)
  if (checked && isSelectable(item)) next.add(itemKey(item))
  else next.delete(itemKey(item))
  return next
}

/** The header checkbox's state over the question's selectable rows. */
export function selectionState(
  selected: ReadonlySet<string>,
  items: readonly QueueItem[],
): 'none' | 'some' | 'all' {
  const selectable = items.filter(isSelectable)
  const count = selectable.filter((i) => selected.has(itemKey(i))).length
  if (count === 0) return 'none'
  return count === selectable.length ? 'all' : 'some'
}

/** Bulk approve or reject is open only when every picked row allows it. */
export function canDecideAll(items: readonly QueueItem[], decision: Decision): boolean {
  return (
    items.length > 0 && items.every((i) => (decision === 'approve' ? i.canApprove : i.canReject))
  )
}

/** The decision's body: each row with the status the screen saw, for the stale check. */
export function decisionEntries(items: readonly QueueItem[]) {
  return items.map((i) => ({
    sourceTable: i.sourceTable,
    entryId: i.id,
    status: i.approvalStatus,
  }))
}

export function pageCount(total: number): number {
  return Math.max(1, Math.ceil(total / PAGE_SIZE))
}

export function pageItems<T>(items: readonly T[], page: number): T[] {
  const start = (page - 1) * PAGE_SIZE
  return items.slice(start, start + PAGE_SIZE)
}

/** The question's emission total, or null when any row has none (GhgApprovalQueue.tsx:297). */
export function emissionTotal(items: readonly QueueItem[]): number | null {
  if (!items.every((i) => i.emission !== null)) return null
  return items.reduce((sum, i) => sum + Number(i.emission || 0), 0)
}

/** The question's status when every row shares one, else null ("Mixed status"). */
export function sharedStatus(items: readonly QueueItem[]): string | null {
  if (!items.length) return null
  const first = items[0].approvalStatus
  return items.every((i) => i.approvalStatus === first) ? first : null
}

/** A year the queue can open: 2015 to this year, else this year (route.ts:217-220). */
export function queueYear(raw: unknown, thisYear: number): number {
  const n = Number(raw)
  return Number.isInteger(n) && n >= FIRST_YEAR && n <= thisYear ? n : thisYear
}

/** A month 1 to 12, else all months. */
export function queueMonth(raw: unknown): number | null {
  const n = Number(raw)
  return Number.isInteger(n) && n >= 1 && n <= 12 ? n : null
}

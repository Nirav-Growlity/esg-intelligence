/** The audit explorer's filters and row folding (audit.md, Screens). */
import type { LogRow } from '@/api/generated/model'

const TEXT_KEYS = [
  'q',
  'from',
  'to',
  'orgId',
  'objectType',
  'objectId',
  'periodFrom',
  'periodTo',
  'changedField',
  'requestId',
] as const
const LIST_KEYS = ['actorId', 'module', 'action', 'source', 'quesCode', 'siteId'] as const

type TextKey = (typeof TEXT_KEYS)[number]
type ListKey = (typeof LIST_KEYS)[number]

/** Filters in the URL use the API's names, so a filtered view is a shareable link. */
export type AuditSearch = Partial<Record<TextKey, string>> &
  Partial<Record<ListKey, string[]>> & { page?: number; platformOnly?: boolean }

export function parseAuditSearch(raw: Record<string, unknown>): AuditSearch {
  const search: AuditSearch = {}
  for (const key of TEXT_KEYS) {
    const value = raw[key]
    if (typeof value === 'string' && value.trim()) search[key] = value.trim()
  }
  for (const key of LIST_KEYS) {
    const value = raw[key]
    const items = (Array.isArray(value) ? value : [value]).filter(
      (item): item is string => typeof item === 'string' && item.trim() !== '',
    )
    if (items.length) search[key] = items
  }
  const page = Number(raw.page)
  if (Number.isInteger(page) && page > 1) search.page = page
  if (raw.platformOnly === true || raw.platformOnly === 'true') search.platformOnly = true
  return search
}

export const PRESETS = [
  'allTime',
  'today',
  'yesterday',
  'last7Days',
  'last30Days',
  'last90Days',
  'thisMonth',
  'thisFY',
  'lastFY',
] as const
export type Preset = (typeof PRESETS)[number]

/** Today as the server counts audit days: Indian dates (audit.md edge case 17). */
export function auditToday(now = new Date()): string {
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Kolkata' }).format(now)
}

function shift(day: string, days: number): string {
  const date = new Date(`${day}T00:00:00Z`)
  date.setUTCDate(date.getUTCDate() + days)
  return date.toISOString().slice(0, 10)
}

export function presetRange(preset: Preset, today: string): { from?: string; to?: string } {
  const [year, month] = today.split('-').map(Number)
  // Financial years run April to March.
  const fyStart = month >= 4 ? year : year - 1
  switch (preset) {
    case 'allTime':
      return { from: undefined, to: undefined }
    case 'today':
      return { from: today, to: today }
    case 'yesterday':
      return { from: shift(today, -1), to: shift(today, -1) }
    case 'last7Days':
      return { from: shift(today, -6), to: today }
    case 'last30Days':
      return { from: shift(today, -29), to: today }
    case 'last90Days':
      return { from: shift(today, -89), to: today }
    case 'thisMonth':
      return { from: `${today.slice(0, 7)}-01`, to: today }
    case 'thisFY':
      return { from: `${fyStart}-04-01`, to: today }
    case 'lastFY':
      return { from: `${fyStart - 1}-04-01`, to: `${fyStart}-03-31` }
  }
}

/** The preset whose range matches the search, if any. */
export function matchingPreset(search: AuditSearch, today: string): Preset | null {
  return (
    PRESETS.find((preset) => {
      const range = presetRange(preset, today)
      return range.from === search.from && range.to === search.to
    }) ?? null
  )
}

export const QUICK_VIEWS = ['all', 'mine', 'deletes', 'approvals', 'bulk'] as const
export type QuickView = (typeof QUICK_VIEWS)[number]

const VIEW_FILTER: Record<Exclude<QuickView, 'all'>, AuditSearch> = {
  mine: { actorId: ['me'] },
  deletes: { action: ['delete'] },
  approvals: { module: ['approvals'] },
  bulk: { source: ['bulk_import'] },
}

/** A quick view keeps the dates and replaces every other filter. */
export function applyQuickView(view: QuickView, search: AuditSearch): AuditSearch {
  const kept: AuditSearch = {}
  if (search.from) kept.from = search.from
  if (search.to) kept.to = search.to
  return view === 'all' ? kept : { ...kept, ...VIEW_FILTER[view] }
}

export function activeQuickView(search: AuditSearch): QuickView | null {
  const rest: AuditSearch = { ...search }
  delete rest.from
  delete rest.to
  delete rest.page
  const keys = Object.keys(rest)
  if (keys.length === 0) return 'all'
  for (const [view, filter] of Object.entries(VIEW_FILTER)) {
    const [key, values] = Object.entries(filter)[0] as [ListKey, string[]]
    if (keys.length === 1 && rest[key]?.length === 1 && rest[key][0] === values[0]) {
      return view as QuickView
    }
  }
  return null
}

export interface RowGroup {
  requestId: string
  rows: LogRow[]
}

/** Neighbouring rows saved by one request fold into one line. */
export function groupRows(rows: LogRow[]): RowGroup[] {
  const groups: RowGroup[] = []
  for (const row of rows) {
    const last = groups.at(-1)
    if (last && row.requestId && last.requestId === row.requestId) last.rows.push(row)
    else groups.push({ requestId: row.requestId, rows: [row] })
  }
  return groups
}

// Old and new action strings both live in the table, so both map to the same label
// (backend audit/labels.py holds the same words for the fallback summary).
const ACTION_LABELS: Record<string, string> = {
  logout: 'Logout',
  login: 'Login',
  insert: 'Added',
  create: 'Added',
  update: 'Updated',
  save: 'Saved',
  draft: 'Saved draft',
  delete: 'Deleted',
  submit: 'Submitted',
  resubmit: 'Resubmitted',
  verify: 'Verified',
  launch: 'Launched',
  close: 'Closed',
  reopen: 'Reopened',
  restore: 'Restored',
  revoke: 'Cancelled',
  approve: 'Approved',
  review: 'Reviewed',
  send: 'Sent',
  send_actions: 'Sent actions',
  respond: 'Responded',
  consent: 'Consented',
  resend_login: 'Resent login',
  request_extension: 'Requested extension',
  approve_extension: 'Approved extension',
  activate: 'Turned on',
  deactivate: 'Turned off',
  login_failed: 'Failed sign-in',
  impersonate_start: 'Started login as',
  impersonate_stop: 'Stopped login as',
  invite: 'Invited',
  import: 'Imported',
  export: 'Exported',
  generate_report: 'Generated report',
  ghg_approval_approved: 'Approved',
  esg_approval_approved: 'Approved',
  ghg_approval_rejected: 'Rejected',
  esg_approval_rejected: 'Rejected',
  esg_count_changed_rejected: 'AutoRejected',
  ghg_approval_self_override: 'SelfApproved',
  esg_approval_self_override: 'SelfApproved',
  ghg_approval_enabled: 'Turned on',
  maker_checker_disabled_delete: 'Turned off',
  EF_BULK_IMPORT: 'BulkImport',
  EF_YEAR_CLONE: 'ClonedYear',
  password_change: 'Changed password',
  password_reset: 'Reset password',
  password_reset_request: 'Requested password reset',
  invite_resent: 'Resent invite',
  invitation_accepted: 'Accepted invitation',
}

function humanize(value: string): string {
  const words = value.replace(/_/g, ' ').toLowerCase()
  return words.charAt(0).toUpperCase() + words.slice(1)
}

/** The key under `audit.actions` for a stored action string, or readable text for one we
 * have no label for. */
export function actionLabelKey(action: string): string {
  return ACTION_LABELS[action] ?? humanize(action)
}

export function readable(value: string): string {
  return humanize(value)
}

const DESTRUCTIVE = new Set(['delete', 'login_failed', 'revoke'])
const CREATIVE = new Set(['create', 'insert', 'invite', 'import', 'approve', 'login'])

/** The colour of the dot beside an action. */
export function actionTone(action: string): 'destructive' | 'success' | 'primary' {
  if (DESTRUCTIVE.has(action) || action.endsWith('_rejected')) return 'destructive'
  if (CREATIVE.has(action) || action.endsWith('_approved')) return 'success'
  return 'primary'
}

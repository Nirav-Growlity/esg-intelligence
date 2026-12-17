/** The staff landing's login filters, display rules and Excel files (navigation.md). */
import type { LoginRow } from '@/api/generated/model'

export interface StaffSearch {
  page: number
  pageSize: number
  from?: string
  to?: string
}

export const PAGE_SIZES = [10, 25, 50, 100] as const
const DEFAULT_SIZE = 10
const MAX_SIZE = 100
const DAY = /^\d{4}-\d{2}-\d{2}$/

function realDay(value: unknown): string | undefined {
  if (typeof value !== 'string' || !DAY.test(value)) return undefined
  const parsed = new Date(`${value}T00:00:00Z`)
  return !Number.isNaN(parsed.getTime()) && parsed.toISOString().slice(0, 10) === value
    ? value
    : undefined
}

function positive(value: unknown): number | undefined {
  const n =
    typeof value === 'number' ? value : typeof value === 'string' ? Number.parseInt(value, 10) : NaN
  return Number.isInteger(n) && n > 0 ? n : undefined
}

/** page.tsx:6-93. With no date in the URL the range is the current UTC month up to today; a
 * bad bound is left open, and a reversed range drops both. */
export function parseStaffSearch(raw: Record<string, unknown>, now = new Date()): StaffSearch {
  const search: StaffSearch = {
    page: positive(raw.page) ?? 1,
    pageSize: Math.min(positive(raw.pageSize) ?? DEFAULT_SIZE, MAX_SIZE),
  }
  // page.tsx:63: empty values count as no filter.
  if (!raw.from && !raw.to) {
    const today = now.toISOString().slice(0, 10)
    return { ...search, from: `${today.slice(0, 8)}01`, to: today }
  }
  const from = realDay(raw.from)
  const to = realDay(raw.to)
  if (from && to && from > to) return search
  return { ...search, ...(from && { from }), ...(to && { to }) }
}

/** DashboardTable.tsx:18-21. */
export function userShown(
  row: Pick<LoginRow, 'userName' | 'userDeleted'>,
  words: { unknownUser: string; deleted: (name: string) => string },
): string {
  if (!row.userName) return words.unknownUser
  return row.userDeleted ? words.deleted(row.userName) : row.userName
}

/** DashboardTable.tsx:7-16: blank, or only zeros between the separators. */
export function ipShown(ip: string, notDetected: string): string {
  const value = ip.trim()
  const digits = value.replace(/[:.]/g, '')
  return !value || !digits || /^0+$/.test(digits) ? notDetected : value
}

export type Cell = string

/** Dashboard.tsx:69-76: wide enough for the longest cell plus 2, from 12 to 40 characters. */
export function columnWidths(headers: string[], rows: Cell[][]): { wch: number }[] {
  return headers.map((header, column) => {
    const longest = rows.reduce(
      (length, row) => Math.max(length, (row[column] ?? '').length),
      header.length,
    )
    return { wch: Math.min(Math.max(longest + 2, 12), 40) }
  })
}

/** One sheet, built in the browser (ADR 0017), as today's dashboard downloads. */
export async function downloadSheet(
  fileName: string,
  sheetName: string,
  headers: string[],
  rows: Cell[][],
): Promise<void> {
  const XLSX = await import('xlsx')
  const sheet = XLSX.utils.aoa_to_sheet([headers, ...rows])
  sheet['!cols'] = columnWidths(headers, rows)
  const book = XLSX.utils.book_new()
  XLSX.utils.book_append_sheet(book, sheet, sheetName)
  XLSX.writeFile(book, `${fileName}.xlsx`)
}

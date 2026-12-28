import type { DocumentLineRow, DocumentRow } from '@/api/generated/model'

export interface Month {
  year: number
  month: number
}

const DAY = /^(\d{4})-(\d{2})-\d{2}$/

/** The months a printed period touches, first to last; none when a date is missing or the
 * period is back to front or longer than a year. */
export function monthsOf(start: string, end: string): Month[] {
  const from = DAY.exec(start)
  const to = DAY.exec(end)
  if (!from || !to) return []
  const first = Number(from[1]) * 12 + Number(from[2]) - 1
  const last = Number(to[1]) * 12 + Number(to[2]) - 1
  if (last < first || last - first > 12) return []
  return Array.from({ length: last - first + 1 }, (_, i) => ({
    year: Math.floor((first + i) / 12),
    month: ((first + i) % 12) + 1,
  }))
}

export const monthKey = ({ year, month }: Month) => `${year}-${month}`

/** What the entry's dry run would save, in tCO2e. */
export function emissionOf(preview: unknown): number | null {
  const entries = (preview as { entries?: { emission: string | null }[] } | null)?.entries
  if (!entries?.length) return null
  return entries.reduce((sum, e) => sum + (e.emission ? Number(e.emission) : 0), 0)
}

/** Only its site or month is missing: the person picks it on the line itself. */
export const picksOnLine = (line: DocumentLineRow) =>
  line.state === 'open' &&
  !line.actionError &&
  (line.problem === 'site' || line.problem === 'period') &&
  Object.keys(line.errors).length === 0

export const isRunning = (document: Pick<DocumentRow, 'status'>) =>
  document.status === 'queued' || document.status === 'reading'

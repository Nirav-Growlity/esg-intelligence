/** A spreadsheet's rows on their way into the entries: one batch per site, each saved whole or
 * not at all (ADR 0040). */
import { ApiError } from '@/api/fetcher'
import { ghgBulkCreateEntries } from '@/api/generated/ghg/ghg'
import { BATCH_SIZE, hasPeriodColumns } from '@/lib/ghg/bulk'
import type { GridRow } from '@/lib/ghg/bulk-rows'

import { SITE } from './rows'

export interface Batch {
  /** Names the batch to the server, which saves it once however often it is sent. */
  importId: string
  rows: GridRow[]
}

/** A category's entries take the request's month, a question's rows carry their own. */
const batchParts = (code: string) => (hasPeriodColumns(code) ? [SITE] : [SITE, 'year', 'month'])

export function batchesOf(rows: readonly GridRow[], code: string): Batch[] {
  const groups = new Map<string, GridRow[]>()
  const again = new Map<string, GridRow[]>()
  const parts = batchParts(code)
  for (const row of rows) {
    const [into, key] = row.sentIn
      ? [again, row.sentIn]
      : [groups, JSON.stringify(parts.map((id) => row.values[id]))]
    into.set(key, [...(into.get(key) ?? []), row])
  }
  return [
    ...[...again].map(([importId, sent]) => ({ importId, rows: sent })),
    ...[...groups.values()].flatMap((group) =>
      Array.from({ length: Math.ceil(group.length / BATCH_SIZE) }, (_, b) => ({
        importId: crypto.randomUUID(),
        rows: group.slice(b * BATCH_SIZE, (b + 1) * BATCH_SIZE),
      })),
    ),
  ]
}

export type Outcome =
  | { kind: 'saved' }
  /** Nothing of the batch was saved: why, by row. */
  | { kind: 'refused'; messages: Map<string, string> }
  /** Something other than the rows is in the way. Without an answer they may be saved. */
  | { kind: 'stopped'; error: unknown; unsure: boolean }

export async function sendBatch(
  { importId, rows }: Batch,
  code: string,
  methodology?: string,
): Promise<Outcome> {
  const { values: first } = rows[0]
  // What the request says for the whole batch.
  const apart = new Set(batchParts(code))
  try {
    await ghgBulkCreateEntries(
      {
        siteId: first[SITE],
        month: first.month,
        year: first.year,
        questionCode: code,
        entries: rows.map(({ values }) => ({
          ...Object.fromEntries(Object.entries(values).filter(([id]) => !apart.has(id))),
          ...(methodology ? { methodology } : {}),
        })),
        rowIndices: rows.map((_, index) => index),
        importId,
        once: true,
      },
      { dryRun: false },
    )
    return { kind: 'saved' }
  } catch (error) {
    if (!(error instanceof ApiError) || error.status >= 500) {
      return { kind: 'stopped', error, unsure: true }
    }
    const { type, errors, detail, title } = error.problem
    if (type === 'already_saved') return { kind: 'saved' }
    if (error.status === 401 || error.status === 429) {
      return { kind: 'stopped', error, unsure: false }
    }
    const messages = new Map<string, string>()
    for (const { field, message } of errors ?? []) {
      const row = rows.at(Number(field.replace(/^entries\./, '')))
      if (row && !messages.has(row.id)) messages.set(row.id, message)
    }
    // A closed site or a missing permission is every row's.
    if (!messages.size) rows.forEach((row) => messages.set(row.id, detail ?? title))
    return { kind: 'refused', messages }
  }
}

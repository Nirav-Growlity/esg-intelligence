/** The entry page footer's sum (AssessmentFooterV2.tsx:35-79, :153). */

export interface SummedRow {
  emission: string | null
  approvalStatus: string | null
  info: Record<string, unknown>
}

/** Approved rows only when any row has a status; each row adds `parseFloat` of its emission
 * (else the stored `emissions`, else `totalConsumption`), skipping what isn't finite, in
 * JavaScript doubles as today; the result is rounded to two decimals. */
export function footerTotal(rows: readonly SummedRow[]): number {
  const anyStatus = rows.some((row) => row.approvalStatus !== null)
  let total = 0
  for (const row of rows) {
    if (anyStatus && row.approvalStatus !== 'approved') continue
    const raw = row.emission ?? row.info.emissions ?? row.info.totalConsumption
    const value = Number.parseFloat(String(raw))
    if (!Number.isFinite(value)) continue
    total += value
  }
  return Number.parseFloat(total.toFixed(2))
}

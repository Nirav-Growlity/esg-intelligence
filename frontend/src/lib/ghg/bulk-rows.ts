/** The bulk import grid's rows and their checks. */
import { isRowEmpty, rowErrors, rowYear } from './bulk'
import type { FormConfig, Values } from './form-engine'

export interface GridRow {
  id: string
  values: Values
  serverError?: string
  /** Its row in the spreadsheet it was read from. */
  fileRow?: number
  /** The batch it was sent in, when no answer came: it may be saved, so it stays as it is. */
  sentIn?: string
}

export interface CheckedRow {
  row: GridRow
  empty: boolean
  errors: Record<string, string>
}

export type ChangeRows = (change: (rows: GridRow[]) => GridRow[]) => void

export const newRow = (values: Values = {}, fileRow?: number): GridRow => ({
  id: crypto.randomUUID(),
  values,
  ...(fileRow === undefined ? {} : { fileRow }),
})

export const hasIssues = ({ row, errors }: CheckedRow) =>
  Object.keys(errors).length > 0 || Boolean(row.serverError)

/** Checks a row once for as long as it does not change: a spreadsheet can bring thousands. */
export function rowChecker(grid: FormConfig | undefined, year: number) {
  const known = new WeakMap<GridRow, CheckedRow>()
  return (row: GridRow): CheckedRow => {
    const before = known.get(row)
    if (before) return before
    const empty = !grid || isRowEmpty(grid.fields, row.values)
    const check = {
      row,
      empty,
      errors: empty ? {} : rowErrors(grid, row.values, rowYear(row.values, year)),
    }
    known.set(row, check)
    return check
  }
}

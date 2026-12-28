/** How a result the assistant looked up is laid out. The figures are the server's; nothing is
 * added up here. */
import type { EmissionsResult, EmissionsRow } from '@/api/generated/model'
import type { EmissionType } from '@/lib/dashboard/filters'
import { changeAmount, toNumber } from '@/lib/dashboard/format'
import { isProtocol, scopeOf } from '@/lib/ghg/questions'

const COLUMNS: Record<EmissionType, readonly string[]> = {
  defra: ['scope1', 'scope2', 'scope3Defra', 'totalDefra', 'avoided'],
  ghg_protocol: ['scope1', 'scope2', 'scope3Protocol', 'totalProtocol', 'avoided'],
}
const TOTAL: Record<EmissionType, string> = { defra: 'totalDefra', ghg_protocol: 'totalProtocol' }

/** The methods a result holds. They count the same activities, so one is shown at a time. */
export const methodsIn = (result: EmissionsResult): EmissionType[] =>
  (['defra', 'ghg_protocol'] as const).filter((method) => TOTAL[method] in result.total.values)

export const columnsOf = (result: EmissionsResult, method: EmissionType): string[] =>
  result.groupBy === 'category'
    ? ['emission']
    : COLUMNS[method].filter((column) => column in result.total.values)

export const headline = (result: EmissionsResult, method: EmissionType) =>
  result.groupBy === 'category' ? 'emission' : TOTAL[method]

export function rowsOf(result: EmissionsResult, method: EmissionType): EmissionsRow[] {
  // The server ranks sites by one method only.
  if (result.groupBy === 'site') {
    const size = (row: EmissionsRow) => toNumber(row.values[headline(result, method)])
    return result.rows.toSorted((a, b) => size(b) - size(a))
  }
  if (result.groupBy !== 'category') return result.rows
  return result.rows.filter(({ key }) =>
    method === 'ghg_protocol' ? isProtocol(key) || scopeOf(key) !== '3' : !isProtocol(key),
  )
}

/** The scopes of each row, for the stacked chart. */
export function stacks(result: EmissionsResult, method: EmissionType) {
  const of = (column: string) => result.rows.map((row) => toNumber(row.values[column]))
  return {
    scope1: of('scope1'),
    scope2: of('scope2'),
    scope3: of(method === 'defra' ? 'scope3Defra' : 'scope3Protocol'),
  }
}

/** Two decimals, four for a figure that would read as nothing: as the answer's text writes it
 * (backend/assistant/figures.py). Formatted from the exact text, never through a float. */
export function amount(value: string, locale: string): string {
  const size = Math.abs(Number(value))
  const digits = size !== 0 && size < 0.01 ? 4 : 2
  return new Intl.NumberFormat(locale, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(value as Intl.StringNumericLiteral)
}

export function percentOf(row: EmissionsRow, column: string, locale: string): string | null {
  const percent = row.percent?.[column]
  return percent == null ? null : changeAmount(Number(percent) / 100, locale)
}

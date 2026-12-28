/** A spreadsheet opened in the browser (ADR 0040): its visible sheets as rows of cells, each with
 * the text the sheet shows and the value behind it. */

export interface Cell {
  /** As the sheet shows it. */
  text: string
  value: string | number | null
  /** The month a date cell falls in. */
  date?: {
    year: number
    month: number
    /** The sheet shows no year ("Apr"), so nobody has seen this one. */
    yearHidden?: true
  }
  /** What its number format prints beside the number: MWh. */
  unit?: string
  /** Its text stands in a merged cell that began in another place. */
  merged?: boolean
  /** The last row, by its number in the file, and column that the cell is merged over. */
  covers?: { row: number; column: number }
}

export interface SheetRow {
  /** Its number in the file, from 1. */
  number: number
  cells: Cell[]
  /** Hidden or filtered out in the workbook. */
  hidden?: true
}

export interface Sheet {
  name: string
  /** The rows that hold anything. */
  rows: SheetRow[]
  width: number
  /** The decimal mark that the kind of file settles. */
  mark?: '.'
}

export const SHEET_TYPES = ['.xlsx', '.xls', '.csv']
export const isSheet = (name: string) =>
  SHEET_TYPES.some((type) => name.toLowerCase().endsWith(type))

// The server's own limit (backend/assistant/sheets.py).
export const MAX_COLUMNS = 60
export const MAX_ROWS = 5_000

type FileFault = 'empty' | 'tooWide' | 'tooLong' | 'unreadable'

export class SheetFileError extends Error {
  readonly fault: FileFault

  constructor(fault: FileFault) {
    super(fault)
    this.name = 'SheetFileError'
    this.fault = fault
  }
}

export const EMPTY_CELL: Cell = { text: '', value: null }

const CURRENCIES = new Set(Intl.supportedValuesOf('currency'))

/** The unit that a number format prints beside the number (12 as "12 MWh"). A currency is none. */
function printedUnit(text: string, format: string): string | undefined {
  if (!/\p{L}/u.test(text)) return undefined
  // [$kr-41D]: the format's own way to write a currency.
  const signs = [...format.matchAll(/\[\$([^\]-]+)/g)].map((found) => found[1])
  return (
    signs
      .reduce((rest, sign) => rest.replaceAll(sign, ' '), text)
      .replace(/\d[\d.,\s]*(?:E[+-]?\d+)?/, ' ')
      .split(/[\s()]+/)
      .filter(
        (word) =>
          /\p{L}/u.test(word) &&
          !/\p{Sc}|^(?:rs\.?|inr|usd|eur|gbp)$/iu.test(word) &&
          !CURRENCIES.has(word),
      )
      .join(' ') || undefined
  )
}

/** Whether a number's format shows another number than the cell holds: 12500 as 12.5, 0.12 as 12%. */
const showsOther = (format: string) =>
  /%|[0#?],+(?![0#?,])/.test(format.replace(/"[^"]*"|\\.|\[[^\]]*\]/g, ''))

/** A file whose values stand between commas writes its decimals with a point: a comma would
 * need quotes. */
function betweenCommas(text: string): boolean {
  // Excel's own way to say it.
  const said = /^sep=(.)/i.exec(text)
  if (said) return said[1] === ','
  const start = text.slice(0, 1024).replace(/"[^"]*"?/g, '')
  const count = (mark: string) => start.split(mark).length
  return count(',') > Math.max(count(';'), count('\t'), count('|'))
}

/** Whether a date's format shows its year, outside the words it quotes. */
const showsYear = (format: string) => /[ye]/i.test(format.replace(/"[^"]*"|\\.|\[[^\]]*\]/g, ''))

export async function openFile(file: File): Promise<Sheet[]> {
  const XLSX = await import('xlsx')
  let book: import('xlsx').WorkBook
  let mark: Sheet['mark']
  try {
    const bytes = await file.arrayBuffer()
    if (file.name.toLowerCase().endsWith('.csv')) {
      const text = new TextDecoder().decode(bytes)
      if (betweenCommas(text)) mark = '.'
      // As text: SheetJS would read 03/04/2026 as an American date, and only some of a column.
      book = XLSX.read(text, { type: 'string', raw: true, dense: true })
    } else {
      // With the styles comes which rows are hidden.
      book = XLSX.read(bytes, { dense: true, cellNF: true, cellStyles: true })
    }
  } catch {
    throw new SheetFileError('unreadable')
  }
  // Left untyped by the library.
  const ssf = XLSX.SSF as {
    is_date: (format: string) => boolean
    parse_date_code: (value: number, how: { date1904: boolean }) => { y: number; m: number } | null
  }
  const date1904 = Boolean(book.Workbook?.WBProps?.date1904)
  const toCell = (cell: import('xlsx').CellObject): Cell => {
    const text = (cell.w ?? (cell.v === undefined ? '' : String(cell.v))).trim()
    if (cell.t === 'n' && typeof cell.v === 'number') {
      if (cell.z !== undefined && ssf.is_date(String(cell.z))) {
        // The day as the sheet counts it; a JavaScript date would move with the time zone.
        const at = ssf.parse_date_code(cell.v, { date1904 })
        if (at) {
          const hidden = showsYear(String(cell.z)) ? {} : { yearHidden: true as const }
          return { text, value: text, date: { year: at.y, month: at.m, ...hidden } }
        }
      }
      const unit = printedUnit(text, String(cell.z ?? ''))
      if (showsOther(String(cell.z ?? ''))) {
        // Nobody can tell which of the two is meant, so it is no amount until a person says.
        const both = `${text} (${String(cell.v)})`
        return { text: both, value: both, ...(unit ? { unit } : {}) }
      }
      return { text, value: cell.v, ...(unit ? { unit } : {}) }
    }
    // An error cell (#REF!) stays as its text, so that it is pointed out and not read as none.
    return text ? { text, value: text } : EMPTY_CELL
  }

  const sheets = book.SheetNames.flatMap((name, n) => {
    const hidden = book.Workbook?.Sheets?.[n]?.Hidden
    const read = hidden ? null : readSheet(name, book.Sheets[name], toCell)
    return read ? [{ ...read, ...(mark ? { mark } : {}) }] : []
  })
  if (!sheets.length) throw new SheetFileError('empty')
  return sheets
}

function readSheet(
  name: string,
  sheet: import('xlsx').WorkSheet,
  toCell: (cell: import('xlsx').CellObject) => Cell,
): Sheet | null {
  const data = (sheet['!data'] ?? []) as ((import('xlsx').CellObject | undefined)[] | undefined)[]
  const grid = new Map<number, Cell[]>()
  let width = 0
  data.forEach((cells, r) => {
    cells?.forEach((cell, c) => {
      const read = cell ? toCell(cell) : EMPTY_CELL
      if (!read.text) return
      const row = grid.get(r) ?? []
      row[c] = read
      grid.set(r, row)
      width = Math.max(width, c + 1)
    })
  })
  // A merged cell holds for every row and column it covers; the file keeps it in the first one.
  for (const { s, e } of sheet['!merges'] ?? []) {
    const first = grid.get(s.r)
    const cell = first?.[s.c]
    if (!first || !cell) continue
    first[s.c] = { ...cell, covers: { row: e.r + 1, column: e.c } }
    for (let r = s.r; r <= e.r; r++) {
      const row = grid.get(r)
      // Only rows that hold something: a merge alone makes no row.
      if (!row) continue
      for (let c = s.c; c <= Math.min(e.c, width - 1); c++) row[c] ??= { ...cell, merged: true }
    }
  }
  if (!grid.size) return null
  if (width > MAX_COLUMNS) throw new SheetFileError('tooWide')
  if (grid.size > MAX_ROWS) throw new SheetFileError('tooLong')
  const rows = [...grid]
    .sort(([a], [b]) => a - b)
    .map(([r, cells]) => ({
      number: r + 1,
      cells: Array.from({ length: width }, (_, c) => cells.at(c) ?? EMPTY_CELL),
      ...(sheet['!rows']?.at(r)?.hidden ? { hidden: true as const } : {}),
    }))
  return { name, rows, width }
}

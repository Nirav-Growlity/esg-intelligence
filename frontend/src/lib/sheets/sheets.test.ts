import { describe, expect, it } from 'vitest'
import * as XLSX from 'xlsx'

import { applyAirportDistance, rowErrors } from '@/lib/ghg/bulk'
import type { FormConfig, FormField } from '@/lib/ghg/form-engine'

import {
  dayOrder,
  decimalMarks,
  isScaled,
  readAmount,
  readDate,
  readMonth,
  readYear,
  yearsNamed,
} from './cells'
import { type Cell, openFile, type Sheet, SheetFileError } from './file'
import {
  datesOrder,
  entriesOf,
  examplesOf,
  headingOf,
  type Layout,
  layoutFrom,
  missing,
  otherUnits,
  sampleOf,
  scaledColumns,
  sheetFields,
  undecidedAmount,
  undecidedDate,
  unnamedMonths,
  withUnits,
  yearInTitles,
} from './layout'
import { buildRows, type Choices, likelySite, sheetGrid } from './rows'

type Raw = string | number | null

function book(
  rows: Raw[][],
  change: (sheet: XLSX.WorkSheet, book: XLSX.WorkBook) => void = () => undefined,
) {
  const made = XLSX.utils.book_new()
  const sheet = XLSX.utils.aoa_to_sheet(rows)
  XLSX.utils.book_append_sheet(made, sheet, 'Fuel')
  change(sheet, made)
  return new File(
    [XLSX.write(made, { type: 'array', bookType: 'xlsx' }) as ArrayBuffer],
    'Fuel.xlsx',
  )
}

const csv = (text: string) => new File([text], 'Fuel.csv')
const cell = (text: string, value: Cell['value'] = text): Cell => ({ text, value })
const texts = (sheet: Sheet) => sheet.rows.map((row) => row.cells.map((c) => c.text))

/** 1 April 2025 as Excel counts days. */
const APRIL = 45748

describe('opening a file', () => {
  it('keeps the rows that hold something under their own numbers', async () => {
    const [sheet] = await openFile(
      book([
        ['Plant', 'Litres'],
        [null, null],
        ['Pune', 1200.5],
      ]),
    )

    expect(sheet).toMatchObject({ name: 'Fuel', width: 2 })
    expect(sheet.rows.map((r) => r.number)).toEqual([1, 3])
    expect(sheet.rows[1].cells[1]).toEqual({ text: '1200.5', value: 1200.5 })
  })

  it('reads a date cell by the day the sheet shows', async () => {
    const file = book([['Date'], [APRIL]], (sheet) => {
      ;(sheet.A2 as XLSX.CellObject).z = 'dd/mm/yyyy'
    })
    const [sheet] = await openFile(file)
    expect(sheet.rows[1].cells[0].date).toEqual({ year: 2025, month: 4 })
  })

  it('counts days from 1904 where the workbook does', async () => {
    const file = book([['Date'], [APRIL - 1462]], (sheet, made) => {
      ;(sheet.A2 as XLSX.CellObject).z = 'dd/mm/yyyy'
      made.Workbook = { WBProps: { date1904: true } }
    })
    const [sheet] = await openFile(file)
    expect(sheet.rows[1].cells[0].date).toEqual({ year: 2025, month: 4 })
  })

  it('leaves the dates and numbers of a CSV file as they are written', async () => {
    const [sheet] = await openFile(csv('Date,Litres\n03/04/2026,"1,200"\n13/04/2026,Größe\n'))
    expect(texts(sheet)).toEqual([
      ['Date', 'Litres'],
      ['03/04/2026', '1,200'],
      ['13/04/2026', 'Größe'],
    ])
  })

  it('gives a merged text to every row it covers', async () => {
    const file = book(
      [
        ['Plant', 'Litres'],
        ['Pune', 1],
        [null, 2],
        ['Delhi', 3],
      ],
      (sheet) => {
        sheet['!merges'] = [XLSX.utils.decode_range('A2:A3')]
      },
    )
    const [sheet] = await openFile(file)
    expect(sheet.rows[2].cells[0]).toEqual({ text: 'Pune', value: 'Pune', merged: true })
  })

  it('knows the rows that are hidden or filtered out', async () => {
    const rows = [
      ['Plant', 'Litres'],
      ['Pune', 1],
      ['Pune', 2],
    ]
    const hide = (sheet: XLSX.WorkSheet) => {
      sheet['!rows'] = [{}, { hidden: true }, {}]
    }
    const [sheet] = await openFile(book(rows, hide))
    expect(sheet.rows.map((r) => Boolean(r.hidden))).toEqual([false, true, false])
  })

  it.each([
    ['0 "MWh"', 'MWh'],
    ['#,##0.0 "m³"', 'm³'],
    ['0 "US gal"', 'US gal'],
    ['[$₹-4009] #,##0 "Cr"', 'Cr'],
    ['General', undefined],
    ['0.00E+00', undefined],
    ['"Rs." #,##0', undefined],
    ['"INR" #,##0', undefined],
    ['#,##0 [$€-407]', undefined],
    ['[$kr-41D] #,##0', undefined],
    ['"US$" #,##0', undefined],
  ])(
    'takes what %s prints beside a number for a unit only when it is one',
    async (format, unit) => {
      const file = book([['Qty'], [1200]], (sheet) => {
        ;(sheet.A2 as XLSX.CellObject).z = format
      })
      expect((await openFile(file))[0].rows[1].cells[0]).toMatchObject({ value: 1200 })
      expect((await openFile(file))[0].rows[1].cells[0].unit).toBe(unit)
    },
  )

  it.each([
    ['#,##0.0,', 12_500, '12.5 (12500)'],
    ['0,,"M"', 3_000_000, '3M (3000000)'],
    ['0%', 0.12, '12% (0.12)'],
  ])('takes no amount from a number that %s shows as another', async (format, value, both) => {
    const file = book([['Waste (tonnes)'], [value]], (sheet) => {
      ;(sheet.A2 as XLSX.CellObject).z = format
    })
    const [sheet] = await openFile(file)
    expect(sheet.rows[1].cells[0]).toMatchObject({ text: both, value: both })
  })

  it('knows the decimal mark of a file whose values stand between commas', async () => {
    const [english] = await openFile(csv('Plant,kWh\nPune,"1,234"\n'))
    const [german] = await openFile(csv('Werk;kWh\nKöln;1.234\n'))
    const [told] = await openFile(csv('sep=;\nWerk;Notes;kWh\nKöln;a, b, c, d, e;1.234\n'))
    expect([english.mark, german.mark, told.mark]).toEqual(['.', undefined, undefined])
  })

  it('leaves out hidden and empty sheets', async () => {
    const file = book([['a']], (_, made) => {
      XLSX.utils.book_append_sheet(made, XLSX.utils.aoa_to_sheet([['x']]), 'Lists')
      XLSX.utils.book_append_sheet(made, XLSX.utils.aoa_to_sheet([]), 'Blank')
      made.Workbook = { Sheets: [{ Hidden: 0 }, { Hidden: 1 }, { Hidden: 0 }] }
    })
    expect((await openFile(file)).map((s) => s.name)).toEqual(['Fuel'])
  })

  it('says why a file can’t be used', async () => {
    await expect(openFile(csv(''))).rejects.toEqual(new SheetFileError('empty'))
    await expect(openFile(csv(Array(61).fill('x').join(',')))).rejects.toEqual(
      new SheetFileError('tooWide'),
    )
    await expect(openFile(csv('x\n'.repeat(5_001)))).rejects.toEqual(new SheetFileError('tooLong'))
  })
})

describe('reading a cell', () => {
  it.each([
    ['03/04/2026', 'day', 2026, 4],
    ['03/04/2026', 'month', 2026, 3],
    ['3-4-26', 'day', 2026, 4],
    ['2026-04-03', 'month', 2026, 4],
    ['2026-04', 'day', 2026, 4],
    ['3 Apr 2026', 'day', 2026, 4],
    ['3rd April, 2026', 'day', 2026, 4],
    ['03-Apr-26', 'day', 2026, 4],
    ['April 3, 2026', 'day', 2026, 4],
    ['Apr-26', 'day', 2026, 4],
    ['04/2026', 'day', 2026, 4],
    ['April 2025', 'day', 2025, 4],
    ["Apr'25", 'day', 2025, 4],
    ['01/04/2025 10:30', 'day', 2025, 4],
    ['2025-04-01T00:00:00.000Z', 'day', 2025, 4],
    ['1 Apr 2025, 10:30:00 PM', 'day', 2025, 4],
    ['01/04/2025 - 30/04/2025', 'day', 2025, 4],
    ['01-04-2025-30-04-2025', 'day', 2025, 4],
    ['1 Apr 2025 to 30 Apr 2025', 'day', 2025, 4],
  ] as const)('%s in %s order is %i-%i', (text, order, year, month) => {
    expect(readDate(cell(text), order)).toEqual({ year, month })
  })

  it.each(['13/13/2026', 'soon', '', '2025-26', '40/01/2026'])('%s is no date', (text) => {
    expect(readDate(cell(text), 'day')).toBeNull()
  })

  it.each([
    '15/04/2025 - 14/05/2025',
    '01/04/2025 to 30/06/2025',
    '01-Apr-25 to 30-Jun-25',
    '2025-04-01 - 2025-06-30',
    '01/04/2025 onwards',
    'Apr-Jun 2025',
    'Apr/May 2025',
    'Jan to Dec 2025',
    'April - March 2026',
    'Q1 2025',
    '1-12',
  ])('%s is no one month', (text) => {
    expect(readDate(cell(text), 'day')).toBeNull()
    expect(readMonth(cell(text))).toBeNull()
  })

  it('takes no plain number for a date', () => {
    expect(readDate(cell('45748', APRIL), 'day')).toBeNull()
  })

  it('finds the order of a column from the day that can’t be a month', () => {
    expect(dayOrder([cell('03/04/2026'), cell('25/04/2026')])).toBe('day')
    expect(dayOrder([cell('03/04/2026'), cell('04/25/2026')])).toBe('month')
    expect(dayOrder([cell('03/04/2026'), cell('05/06/2026')])).toBe('either')
    expect(dayOrder([cell('04/04/2026'), cell('Apr 2026')])).toBe('day')
    // Either end of a period can tell.
    expect(dayOrder([cell('01/04/2025 - 30/04/2025')])).toBe('day')
    expect(dayOrder([cell('01/04/2025 - 03/04/2025')])).toBe('either')
  })

  it('reads a month with or without its year', () => {
    expect(readMonth(cell('April'))).toEqual({ month: 4 })
    expect(readMonth(cell('4', 4))).toEqual({ month: 4 })
    expect(readMonth(cell('Apr-25'))).toEqual({ month: 4, year: 2025 })
    expect(readMonth(cell('Total'))).toBeNull()
  })

  it('takes no year from a date that doesn’t show it', () => {
    const april = { ...cell('Apr'), date: { year: 2023, month: 4, yearHidden: true as const } }
    expect(readMonth(april)).toEqual({ month: 4 })
  })

  it('puts January to March of a financial year in the year after', () => {
    expect(readYear('2025-26', 4)).toBe(2025)
    expect(readYear('FY 2025/26', 3)).toBe(2026)
    expect(readYear('2025-2026', 1)).toBe(2026)
    expect(readYear('2025', 1)).toBe(2025)
    // Not two years in a row, and no month to place.
    expect(readYear('2025-26', undefined)).toBeNull()
    expect(readYear('next year', 1)).toBeNull()
    expect(readYear('April 2025 to March 2026', 1)).toBe(2026)
    for (const text of ['FY25', '25-26', '', '2024 / 2026']) expect(readYear(text, 4)).toBeNull()
  })

  it('finds the year of a sheet in its titles', () => {
    expect(yearsNamed(['Fuel register', 'FY 2025-26'])).toEqual(['2025-26'])
    expect(yearsNamed(['Fuel_2025.xlsx'])).toEqual(['2025'])
    expect(yearsNamed(['Fuel.xlsx'])).toEqual([])
  })

  it.each([
    ['Electricity April 2025 to March 2026', ['2025-26']],
    ['1st Apr 2025 – 31st Mar 2026', ['2025-26']],
    ['Period: 01-04-2025 to 31-03-2026', ['2025-26']],
    ['FY 2025-26 (April 2025 to March 2026)', ['2025-26']],
    ['January 2025 to June 2026', ['2025', '2026']],
    ['April 2024 to March 2026', ['2024', '2026']],
    ['Q4 2025 - Q3 2026', ['2025', '2026']],
    ['2024 and 2025', ['2024', '2025']],
  ])('%s names %j', (title, years) => {
    expect(yearsNamed([title])).toEqual(years)
  })

  it.each([
    [cell('1200.5', 1200.5), 1200.5],
    [cell('1,234.5'), 1234.5],
    [cell('1,20,000'), 120000],
    [cell('-12'), -12],
    [cell(''), null],
    [cell('-'), null],
    // Accounting format writes nought as a dash.
    [cell('-', 0), 0],
    // A thousand times apart, and nothing here tells which.
    [cell('1,234'), '1,234'],
    [cell('1.234'), '1.234'],
    [cell('1234.567'), 1234.567],
    [cell('1234,567'), 1234.567],
    // Never 15, never 125.
    [cell('1,5'), 1.5],
    [cell('0,125'), 0.125],
    [cell('1.234,56'), 1234.56],
    [cell('1,20,000.50'), 120000.5],
    // Never 1200 of something: the person decides.
    [cell('1200 kWh'), '1200 kWh'],
    [cell('#REF!'), '#REF!'],
  ])('%o is the amount %s', (from, amount) => {
    expect(readAmount(from)).toBe(amount)
  })

  it.each([
    ['1,5', '1,234', 1.234],
    ['0,125', '12.500', 12500],
    ['1.234,56', '1.234', 1234],
    ['1 234,5', '1,234', 1.234],
    ['1,234.50', '1,234', 1234],
    ['1.5', '1,234', 1234],
    ['1,20,000', '1.234', 1.234],
  ])('%s in a column says that its %s is %d', (shows, text, amount) => {
    expect(readAmount(cell(text), decimalMarks([cell(shows), cell(text)]))).toBe(amount)
  })

  it('leaves an amount that reads two ways when its column shows both', () => {
    const marks = decimalMarks([cell('1,5'), cell('2.5')])
    const read = ['1,234', '1.234', '1,5', '2.5', '0,125', '1234'].map((text) =>
      readAmount(cell(text), marks),
    )
    expect(read).toEqual(['1,234', '1.234', 1.5, 2.5, 0.125, 1234])
  })

  it.each([
    "'000 kWh",
    'Units (in lakhs)',
    'kWh (thousand)',
    'Spend, INR Mn',
    "Units (000's)",
    '000 kWh',
    'kWh (000s)',
    'kWh x1000',
    'kWh x 1,000',
    'kWh (x 1,00,000)',
    'in 1000 kWh',
    'kWh, in 1,000s',
    '10³ kWh',
    'Kosten in TEUR',
    'Gas (m3 x 1000)',
    'Spend (₹ Cr)',
    'Rs. in Cr.',
    'Rs. crore',
    'Rs. lakh(s)',
    'Lacs',
    'in thousands',
    'mn kWh',
    'Units, million',
    'Spend (INR k)',
    'Spend (€m)',
    'Kosten T€',
    'Consumption (1000 kWh)',
    'Gas (1000 m³)',
    'Qty (1,000 l)',
    'kWh/1000',
    'kWh÷1000',
    'kWh*1000',
    'litres×1000',
    'k kWh',
    'Spend (M USD)',
    '1000 kg bags',
  ])('%s counts thousands or more', (text) => {
    expect(isScaled(text)).toBe(true)
  })

  it.each([
    'Consumption (kWh)',
    'Milling',
    'Gas (m³)',
    'M G Road',
    'K G Mills',
    'Distance km',
    'Spend (INR)',
    'Cost EUR',
    'Service at 10 000 km',
    'Boxes of 10 x 100',
    'Max 1000 kg',
    'Box 100',
    'CR No. 1010',
  ])('%s counts single ones', (text) => {
    expect(isScaled(text)).toBe(false)
  })
})

const type: FormField = {
  id: 'type',
  type: 'select',
  label: 'Fuel',
  options: {
    static: [
      { value: 'diesel', label: 'Diesel (average biofuel blend)' },
      { value: 'lpg', label: 'LPG' },
    ],
  },
  validation: { required: true },
}
const unit: FormField = {
  id: 'unit',
  type: 'select',
  label: 'Unit',
  options: { resolver: 'getAvailableUnits', dependsOn: ['type'] },
  validation: { required: true },
}
const form = {
  fields: [
    type,
    unit,
    { id: 'consumption', type: 'number', label: 'Consumption', validation: { required: true } },
    { id: 'remark', type: 'text', label: 'Remarks' },
    { id: 'document', type: 'file' },
  ],
  emissionFactors: {
    diesel: { 2025: { litres: { label: 'litres' }, kwh: { label: 'kWh' } } },
    lpg: { 2025: { kg: { label: 'kg' }, litres: { label: 'litres' } } },
  },
} as unknown as FormConfig
const fields = sheetFields(form)

const SITES = [
  { id: 'pune', name: 'Pune Plant', country: 'India' },
  { id: 'delhi', name: 'Delhi Office', country: 'India' },
]
const LABELS = { site: 'Site', year: 'Year', month: 'Month' }

function sheetOf(...rows: Raw[][]): Sheet {
  return {
    name: 'Fuel',
    width: Math.max(...rows.map((r) => r.length)),
    rows: rows.map((r, n) => ({
      number: n + 1,
      cells: r.map((v) => (v === null ? cell('', null) : cell(String(v), v))),
    })),
  }
}
const layout = (uses: string[], over: Partial<Layout> = {}): Layout => ({
  header: 0,
  uses,
  monthAmountsFill: '',
  printed: {},
  ...over,
})
const NONE = { year: '', month: '', order: 'day' } as const
const periods = (sheet: Sheet, use: Layout, over: object = {}) =>
  entriesOf(sheet, use, fields, { ...NONE, ...over }).entries.map((e) => [e.year, e.month])

describe('the columns of a sheet', () => {
  const sheet = sheetOf(['Plant', "'000 kWh"], ['Pune', 1200], ['Pune', 1300], ['Delhi', null])

  it('sends the first rows, cut to what the server takes', () => {
    const long = sheetOf(...Array.from({ length: 30 }, () => ['x'.repeat(100)]))
    const sample = sampleOf(long, 'y'.repeat(300))
    expect(sample.rows).toHaveLength(20)
    expect(sample.rows[0][0]).toHaveLength(80)
    expect(sample.fileName).toHaveLength(200)
  })

  it('shows a column by its heading and first different values', () => {
    const use = layout(['@site', 'consumption'])
    expect(headingOf(sheet, use, 0)).toBe('Plant')
    expect(examplesOf(sheet, use, 0)).toEqual(['Pune', 'Delhi'])
  })

  it('takes no unit from a heading beside amounts in thousands', () => {
    const found = {
      headerRow: 0,
      columns: ['@site', 'consumption'],
      monthAmountsFill: '',
      printed: { unit: 'kWh', type: 'diesel' },
      error: '' as const,
    }
    expect(layoutFrom(found, sheet, fields).printed).toEqual({ type: 'diesel' })
  })

  it('refuses every amount under a title that counts thousands, and takes no unit from it', () => {
    const titled = sheetOf(["Power (figures in '000 kWh)"], ['Plant', 'Qty', 'Note'], ['Pune', 12])
    const use = layout(['@site', 'consumption', ''], { header: 1 })
    expect(scaledColumns(titled, use, fields)).toEqual([1])
    const found = {
      headerRow: 1,
      columns: ['@site', '', ''],
      monthAmountsFill: '',
      printed: { unit: 'kWh', type: 'diesel' },
      error: '' as const,
    }
    expect(layoutFrom(found, titled, fields).printed).toEqual({ type: 'diesel' })
  })

  it('takes an address in a title for no count of thousands', () => {
    const under = (title: string) =>
      scaledColumns(
        sheetOf([title], ['Plant', 'kWh'], ['Pune', 1]),
        layout(['@site', 'consumption'], { header: 1 }),
        fields,
      ).length
    for (const title of ['M G Road', 'CR Park, New Delhi', 'Minneapolis, MN']) {
      expect(under(title)).toBe(0)
    }
    for (const title of ['Spend (₹ Cr)', 'INR Mn', 'Rs. in Cr.', 'mn kWh', 'Power, kWh mn']) {
      expect(under(title)).toBe(1)
    }
  })

  it('takes a unit of the form’s list for what it is, though it counts millions', () => {
    const water = sheetFields({
      fields: form.fields,
      emissionFactors: { supply: { 2025: { ml: { label: 'Million litres' } } } },
    })
    const sheetIn = (heading: string) => sheetOf(['Plant', heading], ['Pune', 12])
    const use = layout(['@site', 'consumption'])
    expect(scaledColumns(sheetIn('Water (million litres)'), use, water)).toEqual([])
    expect(scaledColumns(sheetIn("Water ('000 million litres)"), use, water)).toEqual([1])
    expect(scaledColumns(sheetIn('Water (million litres)'), use, fields)).toEqual([1])
  })

  it('knows what the person must still say', () => {
    expect(missing(sheet, layout(['', 'consumption']))).toEqual({
      site: true,
      month: true,
      year: true,
    })
    expect(missing(sheet, layout(['@site', '@date']))).toEqual({
      site: false,
      month: false,
      year: false,
    })
    const wide = sheetOf(['Apr-25', 'May-25'], [1, 2])
    expect(missing(wide, layout(['@month_amount', '@month_amount'])).year).toBe(false)
    const bare = sheetOf(['Apr', 'May'], [1, 2])
    expect(missing(bare, layout(['@month_amount', '@month_amount'])).year).toBe(true)
  })

  it('names the month columns that say no month, and dates that can be read two ways', () => {
    const wide = sheetOf(['Apr', 'Q1 total'], [1, 2])
    expect(unnamedMonths(wide, layout(['@month_amount', '@month_amount']))).toEqual([1])
    const dated = sheetOf(['Date'], ['03/04/2026'])
    expect(datesOrder(dated, layout(['@date']))).toBe('either')
    const spans = sheetOf(['Date'], ['Apr 2025'], ['01/04/2025 - 03/04/2025'])
    expect(datesOrder(spans, layout(['@date']))).toBe('either')
    expect(undecidedDate(spans, layout(['@date']))?.text).toBe('01/04/2025 - 03/04/2025')
  })

  it('finds the year above the headings, else in the names', () => {
    const titled = sheetOf(['FY 2025-26'], ['Plant'], ['2019'])
    expect(yearInTitles(titled, layout([''], { header: 1 }), 'x.xlsx')).toBe('2025-26')
    expect(yearInTitles(sheet, layout([]), 'Fuel 2024.xlsx')).toBe('2024')
  })

  it('takes no year from FY 2025, which can be either of two', () => {
    const titled = sheetOf(['Register FY 2025'], ['Plant'], ['2019'])
    expect(yearInTitles(titled, layout([''], { header: 1 }), 'Fuel.xlsx')).toBeNull()
    for (const text of [
      'FY2025',
      'FYE 2025',
      'FY ending 2025',
      'Year ending March 2025',
      'Year ended 31 March 2025',
      '2025 FY',
    ]) {
      expect(readYear(text, 6)).toBeNull()
    }
    expect(readYear('Year 2025', 6)).toBe(2025)
  })

  it('takes no year from titles that name several', () => {
    const under = layout([''], { header: 1 })
    const both = sheetOf(['2024 and 2025'], ['Plant'])
    expect(yearInTitles(both, under, 'Fuel 2025.xlsx')).toBeNull()
    const printed = sheetOf(['Printed 05/01/2026', 'FY 2025-26'], ['Plant'])
    expect(yearInTitles(printed, under, 'x.xlsx')).toBeNull()
    const spanning = sheetOf(['Power, April 2025 to March 2026'], ['Plant'])
    expect(yearInTitles(spanning, under, 'x.xlsx')).toBe('2025-26')
  })
})

describe('the entries of a sheet', () => {
  it('leaves out sums and rows without an amount, and says which', () => {
    const sheet = sheetOf(
      ['Plant', 'kWh'],
      ['Pune', 1],
      ['Delhi', null],
      ['Kochi', '-'],
      ['Goa', 'about 5'],
      ['Total', 6],
      ['Grand Total:', 6],
    )
    const found = entriesOf(sheet, layout(['@site', 'consumption']), fields, NONE)
    expect(found.entries.map((e) => e.site)).toEqual(['Pune', 'Goa'])
    expect(found).toMatchObject({ empty: [3, 4], totals: [6, 7] })
  })

  it.each([
    'Total',
    'Pune Total',
    'Total Pune',
    'Total (kWh)',
    'Q1 Total',
    'Sub-total',
    'Pune subtotal:',
    'Grand Total 2025',
    'Pune Total 2025',
    'Pune Total FY 2025-26',
  ])('takes a row with %s for a sum', (text) => {
    const site = sheetOf(['Plant', 'Date', 'kWh'], [text, 'Apr 2025', 6])
    const other = sheetOf(['', 'Plant', 'Date', 'kWh'], [text, null, null, 6])
    const month = sheetOf(['Month', 'Plant', 'kWh'], [text, 'Pune', 6])
    for (const [sheet, uses] of [
      [site, ['@site', '@date', 'consumption']],
      [other, ['', '@site', '@date', 'consumption']],
      [month, ['@month', '@site', 'consumption']],
    ] as const) {
      const found = entriesOf(sheet, layout([...uses]), fields, NONE)
      expect(found).toMatchObject({ entries: [], totals: [2] })
    }
  })

  it('finds a sum that doesn’t say so by what it adds up to', () => {
    const wide = (last: Raw[]) =>
      entriesOf(
        sheetOf(['Meter', 'Apr', 'May'], ['M1', 10, 1.5], ['M2', 20, 2], ['M3', 5, 3], last),
        layout(['', '@month_amount', '@month_amount'], { monthAmountsFill: 'consumption' }),
        fields,
        { ...NONE, year: '2025' },
      )
    for (const last of [
      ['Sum', 35, 6.5],
      ['All sites', 35, 6.5],
      [null, 35, 6.5],
      ['Gesamt', 1, 1],
    ]) {
      expect(wide(last)).toMatchObject({ totals: [5] })
      expect(wide(last).entries).toHaveLength(6)
    }
    expect(wide(['M4', 35, 7]).totals).toEqual([])

    // One amount a row, and nothing that says when.
    const plain = (last: Raw[], hide = false) => {
      const sheet = sheetOf(['Meter', 'kWh'], ['M1', 10], ['M2', 20], ['M3', 40], last)
      if (hide) sheet.rows[2].hidden = true
      return entriesOf(sheet, layout(['', 'consumption']), fields, NONE).totals
    }
    expect(plain(['Overall', 70])).toEqual([5])
    expect(plain(['Overall', 71])).toEqual([])
    // The workbook's sum counts the hidden row too.
    expect(plain([null, 70], true)).toEqual([5])
    expect(plain([null, 50], true)).toEqual([5])

    // Sums by site, then the sum of them all.
    const long = sheetOf(
      ['Plant', 'Date', 'kWh'],
      ['Pune', 'Apr 2025', 1],
      ['Pune', 'May 2025', 2],
      ['', '', 3],
      ['Goa', 'Apr 2025', 4],
      ['Goa', 'May 2025', 5],
      ['Goa', '', 9],
      ['', '', 12],
    )
    const found = entriesOf(long, layout(['@site', '@date', 'consumption']), fields, NONE)
    expect(found.totals).toEqual([4, 7, 8])
    // An entry like any other, though it is what the two above add up to.
    const chance = sheetOf(['Date', 'kWh'], ['Apr 2025', 1], ['May 2025', 2], ['Jun 2025', 3])
    expect(entriesOf(chance, layout(['@date', 'consumption']), fields, NONE).totals).toEqual([])
  })

  it('keeps the entries of a company whose name begins with Total', () => {
    const supplier = sheetOf(
      ['Supplier', 'Plant', 'Date', 'kWh'],
      ['Total Energies Ltd', 'Pune', 'Apr 2025', 5],
      ['Total Energies Ltd', null, null, 5],
    )
    const kept = entriesOf(supplier, layout(['', '@site', '@date', 'consumption']), fields, NONE)
    expect(kept.entries.map((e) => e.row)).toEqual([2])
    expect(kept.totals).toEqual([3])

    const depot = sheetOf(
      ['Plant', 'Fuel', 'Unit', 'Qty'],
      ['Total Energies Depot', 'LPG', 'kg', 5],
      ['Total Pune', null, 'kg', 5],
      ['Pune Total', 'LPG', 'kg', 5],
    )
    const found = entriesOf(depot, layout(['@site', 'type', 'unit', 'consumption']), fields, NONE)
    expect(found.entries.map((e) => e.site)).toEqual(['Total Energies Depot'])
    expect(found.totals).toEqual([3, 4])
  })

  it('makes no entry of a hidden row, and says which', () => {
    const sheet = sheetOf(['Power'], ['Plant', 'kWh'], ['Pune', 1], ['Goa', 2], ['Total', 3])
    for (const n of [0, 3, 4]) sheet.rows[n].hidden = true
    const use = layout(['@site', 'consumption'], { header: 1 })
    const found = entriesOf(sheet, use, fields, NONE)
    expect(found.entries.map((e) => e.site)).toEqual(['Pune'])
    expect(found).toMatchObject({ hidden: [4, 5], totals: [], empty: [] })
  })

  it('reads the decimal mark of a column from all its cells, the months’ columns together', () => {
    const amountsOf = (sheet: Sheet, uses: string[], fill = '') =>
      entriesOf(sheet, layout(uses, { monthAmountsFill: fill }), fields, NONE).entries.map(
        (e) => e.cells.consumption?.value,
      )
    const one = sheetOf(['Plant', 'kWh'], ['Pune', '1.234'], ['Goa', '0,125'], ['Goa', '1.234,5'])
    expect(amountsOf(one, ['@site', 'consumption'])).toEqual([1234, 0.125, 1234.5])
    const wide = sheetOf(['Apr', 'May'], ['1,234', '2,5'])
    expect(amountsOf(wide, ['@month_amount', '@month_amount'], 'consumption')).toEqual([1.234, 2.5])
    const mixed = sheetOf(['Plant', 'kWh'], ['Pune', '1,234'], ['Goa', '0,5'], ['Goa', '0.5'])
    expect(amountsOf(mixed, ['@site', 'consumption'])).toEqual(['1,234', 0.5, 0.5])
  })

  it('asks how an amount is written when nothing in the sheet tells', () => {
    const uses = layout(['@site', 'consumption', 'remark'])
    const sheet = sheetOf(['Plant', 'kWh', 'Remarks'], ['Köln', '1.234', '1,5'], ['Bonn', 7, ''])
    expect(undecidedAmount(sheet, uses, fields)?.text).toBe('1.234')
    const amountsWith = (over: object) =>
      entriesOf(sheet, uses, fields, { ...NONE, ...over }).entries.map(
        (e) => e.cells.consumption?.value,
      )
    expect(amountsWith({})).toEqual(['1.234', 7])
    expect(amountsWith({ mark: ',' })).toEqual([1234, 7])
    expect(amountsWith({ mark: '.' })).toEqual([1.234, 7])
    // Settled by the kind of file, or by another column of amounts.
    expect(undecidedAmount({ ...sheet, mark: '.' }, uses, fields)).toBeUndefined()
    const mixed = sheetOf(['Plant', 'kWh'], ['Pune', '1,5'], ['Pune', '2.5'], ['Pune', '1.234'])
    expect(undecidedAmount(mixed, uses, fields)?.text).toBe('1.234')
    const read = entriesOf(mixed, uses, fields, { ...NONE, mark: ',' }).entries
    expect(read.map((e) => e.cells.consumption?.value)).toEqual([1.5, 2.5, 1234])
    const other = sheetOf(['Apr', 'kWh'], ['2,5', '1.234'])
    const both = layout(['@month_amount', 'consumption'], { monthAmountsFill: 'consumption' })
    expect(undecidedAmount(other, both, fields)).toBeUndefined()
  })

  it('refuses a column in another unit than its field’s own', () => {
    const tonnes: FormField = { id: 'no_of_tonne', type: 'number', label: 'Tonnes' }
    const weigh = (heading: string, title = '') =>
      otherUnits(
        sheetOf([title], ['Plant', heading], ['Pune', 2500]),
        layout(['@site', 'no_of_tonne'], { header: 1 }),
        [...fields, tonnes],
      )
    expect(weigh('Weight (kg)')).toEqual(new Map([[1, { wanted: 'Tonnes', written: 'kg' }]]))
    expect(weigh('Weight', 'Waste in kg').size).toBe(1)
    expect(weigh('Distance (km)').size).toBe(1)
    expect(weigh('Weight', 'Deliveries, distances in km').size).toBe(0)
    for (const same of ['Weight (MT)', 'Weight', 'Metric tons', 'Quintals or kg']) {
      expect(weigh(same).size).toBe(0)
    }
  })

  it('takes a unit from beside the amounts, over what Claude read elsewhere', () => {
    const unitIn = (heading: string, printed: Record<string, string> = {}, title = '') =>
      withUnits(
        sheetOf([title], ['Plant', heading], ['Pune', 12]),
        layout(['@site', 'consumption'], { header: 1, printed }),
        fields,
      ).printed.unit
    expect(unitIn('Qty (MWh)')).toBe('MWh')
    expect(unitIn('Qty (MWh)', { unit: 'kWh' })).toBe('MWh')
    expect(unitIn('Qty (kwh)', { unit: 'kWh (Net CV)' })).toBe('kWh (Net CV)')
    expect(unitIn('Qty', {}, 'Power, MWh')).toBe('MWh')
    expect(unitIn('Qty', { unit: 'kWh' })).toBe('kWh')
    const months = sheetOf(['Apr (kWh)', 'May (MWh)'], [1, 2])
    const use = layout(['@month_amount', '@month_amount'], {
      monthAmountsFill: 'consumption',
      printed: { unit: 'kWh' },
    })
    expect(withUnits(months, use, fields).printed).toEqual({})
  })

  it('leaves a number whose format prints a unit as its text, unless the sheet names that unit', () => {
    const amountIn = (heading: string, unitCell: string, printed = {}) => {
      const sheet = sheetOf(['Unit', heading], [unitCell, 12])
      sheet.rows[1].cells[1] = { text: '12 MWh', value: 12, unit: 'MWh' }
      const use = layout(['unit', 'consumption'], { printed })
      return entriesOf(sheet, use, fields, NONE).entries[0].cells.consumption?.value
    }
    expect(amountIn('Qty', '')).toBe('12 MWh')
    expect(amountIn('Qty (kWh)', '')).toBe('12 MWh')
    expect(amountIn('Qty', 'kWh')).toBe('12 MWh')
    expect(amountIn('Qty (MWh)', '')).toBe(12)
    expect(amountIn('Qty', 'mwh')).toBe(12)
    expect(amountIn('Qty', '', { unit: 'MWh' })).toBe(12)
  })

  it('gives the months the year that stands above them', async () => {
    const file = book(
      [
        ['Power 2019'],
        ['Plant', 2025, null, '2026'],
        [null, 'Nov', 'Dec', 'Jan'],
        ['Pune', 1, 2, 3],
      ],
      (sheet) => {
        sheet['!merges'] = [XLSX.utils.decode_range('B2:C2')]
      },
    )
    const [sheet] = await openFile(file)
    const use = layout(['@site', '@month_amount', '@month_amount', '@month_amount'], {
      header: 2,
      monthAmountsFill: 'consumption',
    })
    expect(periods(sheet, use, { year: '2019' })).toEqual([
      [2025, 11],
      [2025, 12],
      [2026, 1],
    ])
    expect(missing(sheet, use).year).toBe(false)
    expect(yearInTitles(sheet, use, 'x.xlsx')).toBeNull()
  })

  it('leaves a month open when several years stand above the others', () => {
    const sheet = sheetOf([2025, null, 2026, null], ['Nov', 'Dec', 'Jan', 'Feb'], [1, 2, 3, 4])
    const use = layout(Array(4).fill('@month_amount') as string[], {
      header: 1,
      monthAmountsFill: 'consumption',
    })
    expect(periods(sheet, use, { year: '2025' })).toEqual([
      [2025, 11],
      [null, 12],
      [2026, 1],
      [null, 2],
    ])
    expect(missing(sheet, use).year).toBe(false)
  })

  it('takes no year above a month from a date, nor before the row’s own', () => {
    const use = layout(['@year', '@month_amount'], { header: 1, monthAmountsFill: 'consumption' })
    const own = sheetOf([null, 'Power 2025'], ['Y', 'Apr'], [2024, 5])
    expect(periods(own, use)).toEqual([[2024, 4]])
    const headed = sheetOf(['Y', 'Apr-25'], [2024, 5])
    // Two years for one month: a person says which.
    expect(periods(headed, { ...use, header: 0 })).toEqual([[null, 4]])
    const printed = sheetOf([null, 'Printed 05/01/2026'], ['Plant', 'Apr'], ['Pune', 5])
    const months = { ...use, uses: ['@site', '@month_amount'] }
    expect(periods(printed, months, { year: '2025' })).toEqual([[2025, 4]])
    const financial = sheetOf([null, 'FY 2025-26'], ['Plant', 'Jan'], ['Pune', 5])
    expect(periods(financial, months)).toEqual([[2026, 1]])
  })

  it('asks for the year of a month heading that shows none', async () => {
    const file = book(
      [
        ['Plant', APRIL - 730],
        ['Pune', 5],
      ],
      (sheet) => {
        ;(sheet.B1 as XLSX.CellObject).z = 'mmm'
      },
    )
    const [sheet] = await openFile(file)
    const use = layout(['@site', '@month_amount'], { monthAmountsFill: 'consumption' })
    expect(missing(sheet, use).year).toBe(true)
    expect(periods(sheet, use, { year: '2025' })).toEqual([[2025, 4]])
  })

  it('makes one entry of each month that has its own column', () => {
    const sheet = sheetOf(
      ['Plant', 'Apr', 'Mar', 'Total'],
      ['Pune', 10, 20, 30],
      ['Goa', null, 5, 5],
    )
    const use = layout(['@site', '@month_amount', '@month_amount', ''], {
      monthAmountsFill: 'consumption',
    })
    const { entries } = entriesOf(sheet, use, fields, { ...NONE, year: '2025-26' })
    expect(entries.map((e) => [e.site, e.year, e.month, e.cells.consumption?.value])).toEqual([
      ['Pune', 2025, 4, 10],
      ['Pune', 2026, 3, 20],
      ['Goa', 2026, 3, 5],
    ])
  })

  it('never splits a period over two months', () => {
    const sheet = sheetOf(
      ['From', 'To', 'kWh'],
      ['01/04/2025', '30/04/2025', 1],
      ['15/04/2025', '14/05/2025', 2],
      ['01/05/2025', null, 7],
    )
    expect(periods(sheet, layout(['@from', '@to', 'consumption']))).toEqual([
      [2025, 4],
      [2025, null],
      [null, null],
    ])
  })

  it('leaves a date it can’t read open instead of taking the month for all', () => {
    const sheet = sheetOf(['Date', 'kWh'], ['soon', 1])
    expect(periods(sheet, layout(['@date', 'consumption']), { year: '2025', month: '4' })).toEqual([
      [null, null],
    ])
  })

  it('takes month and year from their own columns, or the ones the person gives', () => {
    const own = sheetOf(['M', 'Y', 'kWh'], ['Jan', '2025-26', 1], ['Apr', 2025, 2])
    expect(periods(own, layout(['@month', '@year', 'consumption']))).toEqual([
      [2026, 1],
      [2025, 4],
    ])
    const none = sheetOf(['kWh'], [1])
    expect(periods(none, layout(['consumption']), { year: '2025', month: '6' })).toEqual([
      [2025, 6],
    ])
  })

  describe('an amount merged over several cells', () => {
    const merged = async (rows: Raw[][], range: string) =>
      (
        await openFile(
          book(rows, (sheet) => {
            sheet['!merges'] = [XLSX.utils.decode_range(range)]
          }),
        )
      )[0]
    const use = layout(['@site', '@date', 'type', 'consumption'])

    it('is one entry, whole where its rows agree', async () => {
      const sheet = await merged(
        [
          ['Plant', 'Date', 'Fuel', 'kWh'],
          ['Pune', 'Apr 2025', 'LPG', 30],
          ['Pune', 'Apr 2025', null, null],
          ['Goa', 'Apr 2025', 'LPG', null],
        ],
        'D2:D3',
      )
      const found = entriesOf(sheet, use, fields, NONE)
      expect(found.entries).toMatchObject([
        { row: 2, site: 'Pune', year: 2025, month: 4, cells: { type: { text: 'LPG' } } },
      ])
      expect(found.entries[0].cells.consumption?.value).toBe(30)
      expect(found.empty).toEqual([4])
    })

    it('leaves open what its rows say differently', async () => {
      const sheet = await merged(
        [
          ['Plant', 'Date', 'Fuel', 'kWh'],
          ['Pune', 'Nov 2025', 'LPG', 30],
          ['Pune', 'Dec 2025', 'Diesel', null],
          ['Goa', 'Dec 2025', 'LPG', 40],
          ['Pune', 'Jan 2026', 'LPG', null],
        ],
        'D2:D3',
      )
      const found = entriesOf(sheet, use, fields, NONE)
      expect(found.entries).toMatchObject([
        { row: 2, site: 'Pune', year: 2025, month: null, cells: { type: { text: '' } } },
        { row: 4, site: 'Goa', year: 2025, month: 12 },
      ])
      expect(found.empty).toEqual([5])

      const sites = await merged(
        [
          ['Plant', 'Date', 'Fuel', 'kWh'],
          ['Pune', 'Dec 2025', 'LPG', 30],
          ['Goa', 'Jan 2026', 'LPG', null],
        ],
        'D2:D3',
      )
      const both = entriesOf(sites, use, fields, NONE)
      expect(both.entries).toMatchObject([{ site: null, year: null, month: null }])
      expect(both.empty).toEqual([])
    })

    it('belongs to no month when it spans several months’ columns', async () => {
      const sheet = await merged(
        [
          ['Plant', 'Apr 2025', 'May 2025'],
          ['Pune', 30],
        ],
        'B2:C2',
      )
      const months = layout(['@site', '@month_amount', '@month_amount'], {
        monthAmountsFill: 'consumption',
      })
      expect(periods(sheet, months)).toEqual([[2025, null]])
      const years = await merged([['Year', 'Apr'], [2024, 30], [2025]], 'B2:B3')
      const yearly = layout(['@year', '@month_amount'], { monthAmountsFill: 'consumption' })
      expect(periods(years, yearly)).toEqual([[null, 4]])
    })
  })
})

describe('the rows for the grid', () => {
  const grids = new Map([[2025, sheetGrid(form, SITES, 2025, LABELS)]])
  const build = (
    sheet: Sheet,
    use: Layout,
    { choices = new Map(), siteId = 'pune' }: { choices?: Choices; siteId?: string } = {},
  ) =>
    buildRows({
      entries: entriesOf(sheet, use, fields, { ...NONE, year: '2025', month: '4' }).entries,
      grids,
      layout: use,
      sites: SITES,
      siteId,
      choices,
    })
  const uses = ['@site', 'type', 'unit', 'consumption']

  it('fills a row from cells that name their options', () => {
    const { rows, words } = build(
      sheetOf(['Plant', 'Fuel', 'Unit', 'Qty'], ['pune plant', 'lpg', 'KG', 12]),
      layout(uses),
    )
    expect(rows.get(2025)).toMatchObject([
      {
        row: 2,
        values: {
          site: 'pune',
          year: '2025',
          month: '4',
          type: 'lpg',
          unit: 'kg',
          consumption: 12,
        },
      },
    ])
    expect(words).toEqual([])
  })

  it('asks once for a word, however many rows hold it, then for what depends on it', () => {
    const sheet = sheetOf(
      ['Plant', 'Fuel', 'Unit', 'Qty'],
      ['Pune Plant', 'HSD', 'Ltr', 1],
      ['Pune Plant', ' hsd ', 'Ltr', 2],
    )
    const first = build(sheet, layout(uses))
    expect(first.words.map((w) => [w.text.trim(), w.value, [...w.rows]])).toEqual([
      ['HSD', null, [2, 3]],
    ])
    // Pointed out by the grid until it is settled.
    expect(first.rows.get(2025)?.[0].values).toMatchObject({ type: 'HSD', unit: null })

    const choices = new Map<string, string | null>([[first.words[0].key, 'diesel']])
    const second = build(sheet, layout(uses), { choices })
    expect(second.words.map((w) => w.text.trim())).toEqual(['HSD', 'Ltr'])
    expect(second.words[1].options.map((o) => o.value).sort()).toEqual(['kwh', 'litres'])

    choices.set(second.words[1].key, 'litres')
    const { rows } = build(sheet, layout(uses), { choices })
    expect(rows.get(2025)?.map(({ values }) => [values.type, values.unit])).toEqual([
      ['diesel', 'litres'],
      ['diesel', 'litres'],
    ])
  })

  it('shows a unit taken from a heading, though it names its option', () => {
    const sheet = sheetOf(['Fuel', 'Qty (kg)'], ['LPG', 5])
    const { words, rows } = build(
      sheet,
      layout(['type', 'consumption'], { printed: { unit: 'kg' } }),
    )
    expect(words).toMatchObject([{ text: 'kg', from: 'heading', value: 'kg' }])
    expect(rows.get(2025)?.[0].values).toMatchObject({ unit: 'kg' })
  })

  it('asks when a name stands for several options, or the only unit is not the sheet’s', () => {
    const one = {
      ...form,
      fields: [
        {
          ...type,
          options: {
            static: ['Diesel', 'Petrol'].map((group) => ({
              value: `${group} small`,
              label: 'Small car',
              group,
            })),
          },
        },
        {
          ...unit,
          options: { static: [{ value: 'kwh', label: 'kWh' }] },
        },
        form.fields[2],
      ],
    }
    const made = (sheet: Sheet, use: Layout) =>
      buildRows({
        entries: entriesOf(sheet, use, fields, { ...NONE, year: '2025', month: '4' }).entries,
        grids: new Map([[2025, sheetGrid(one, SITES, 2025, LABELS)]]),
        layout: use,
        sites: SITES,
        siteId: 'pune',
        choices: new Map(),
      })
    const sheet = sheetOf(
      ['Car', 'Unit', 'Qty'],
      ['Small car', 'MWh', 5],
      ['Petrol - Small car', null, 6],
    )
    const { words, rows } = made(sheet, layout(['type', 'unit', 'consumption']))
    expect(words.map((w) => [w.text, w.value])).toEqual([
      ['Small car', null],
      ['MWh', null],
      ['', 'kwh'],
    ])
    expect(rows.get(2025)?.map((r) => r.values.type)).toEqual(['Small car', 'Petrol small'])
  })

  it('asks for each fuel’s unit when the sheet names none', () => {
    const { words } = build(
      sheetOf(['Fuel', 'Qty'], ['LPG', 5], ['Diesel (average biofuel blend)', 6]),
      layout(['type', 'consumption']),
    )
    expect(words.map((w) => [w.text, w.of])).toEqual([
      ['', 'LPG'],
      ['', 'Diesel (average biofuel blend)'],
    ])
  })

  it('takes a country from the site, also when the list words it otherwise', () => {
    const country = (label: string) =>
      sheetGrid(
        {
          fields: [
            {
              id: 'type',
              type: 'select',
              label: 'Name of Country',
              options: {
                static: [
                  { value: 'c1', label },
                  { value: 'c2', label: 'France' },
                ],
              },
              validation: { required: true },
            },
          ],
          emissionFactors: {},
        },
        SITES,
        2025,
        LABELS,
      )
    const [exact, other] = ['India', 'India (national grid)'].map(
      (label) =>
        buildRows({
          entries: entriesOf(
            sheetOf(['Plant'], ['Pune Plant', 1]),
            layout(['@site', 'consumption']),
            fields,
            {
              ...NONE,
              year: '2025',
              month: '4',
            },
          ).entries,
          grids: new Map([[2025, country(label)]]),
          layout: layout([]),
          sites: SITES,
          siteId: '',
          choices: new Map(),
        }).words[0],
    )
    expect(exact).toMatchObject({ text: 'India', from: 'site', value: 'c1' })
    expect(other).toMatchObject({ text: 'India', from: 'site', value: null })
  })

  it('leaves a year it can’t read open in the latest year’s grid', () => {
    const sheet = sheetOf(
      ['Month', 'Year', 'Qty'],
      ['Apr', 'FY25', 1],
      ['Apr', '25-26', 2],
      ['Apr', null, 7],
      ['Apr', 'FY 2025', 5],
      ['Jan-26', '2025', 5],
      ['Apr', '2025-26', 4],
    )
    const { rows } = build(sheet, layout(['@month', '@year', 'consumption']))
    const values = rows.get(2025)?.map((r) => r.values) ?? []
    expect(values.map((v) => [v.year, v.month])).toEqual([
      [null, '4'],
      [null, '4'],
      [null, '4'],
      [null, '4'],
      [null, '1'],
      ['2025', '4'],
    ])
    const grid = grids.get(2025) as FormConfig
    expect(rowErrors(grid, values[0], 2025)).toHaveProperty('year')
    expect(rowErrors(grid, values[5], 2025)).not.toHaveProperty('year')
  })

  describe('a flight', () => {
    const flights = {
      fields: [
        { id: 'no_of_passenger', type: 'number', label: 'Passengers' },
        { id: 'origin_airport', type: 'airport_autocomplete', hideInExcel: true },
        { id: 'destination_airport', type: 'airport_autocomplete', hideInExcel: true },
        {
          id: 'travel',
          type: 'number',
          label: 'Kilometers Travelled',
          visibility: { resolver: 'isEditingHistoricalEntry' },
          validation: { required: { when: { resolver: 'isEditingHistoricalEntry' } } },
        },
      ],
      emissionFactors: {},
    } as unknown as FormConfig
    const grid = sheetGrid(flights, SITES, 2025, LABELS)
    const fly = async (km: Raw) => {
      const use = layout(['no_of_passenger', 'travel', 'origin_airport', 'destination_airport'])
      const { rows } = buildRows({
        entries: entriesOf(
          sheetOf(['Pax', 'Km', 'From', 'To'], [2, km, 'bom', 'del']),
          use,
          sheetFields(flights),
          { ...NONE, year: '2025', month: '4' },
        ).entries,
        grids: new Map([[2025, grid]]),
        layout: use,
        sites: SITES,
        siteId: 'pune',
        choices: new Map(),
      })
      const built = rows.get(2025)?.[0].values ?? {}
      return { built, after: await applyAirportDistance(built, () => Promise.resolve(1150)) }
    }

    it('keeps the sheet’s own distance over the one between its airports', async () => {
      const { built, after } = await fly(2400)
      expect(built.travel).toBe(2400)
      expect(after.travel).toBe(2400)
      expect(rowErrors(grid, after, 2025)).toEqual({})
    })

    it('takes the airports’ distance when the sheet has none', async () => {
      const { built, after } = await fly(null)
      expect(rowErrors(grid, built, 2025)).toHaveProperty('travel')
      expect(after.travel).toBe(1150)
    })

    it('points out a distance that is no number', async () => {
      const { after } = await fly('2400 km')
      expect(rowErrors(grid, after, 2025)).toHaveProperty('travel')
    })
  })

  it('never puts a blank site on the site chosen for all', () => {
    const { rows } = build(sheetOf(['Plant', 'Qty'], [null, 5]), layout(['@site', 'consumption']), {
      siteId: 'pune',
    })
    expect(rows.get(2025)?.[0].values.site).toBeNull()
  })

  it('suggests the one site a name can mean', () => {
    expect(likelySite(SITES, 'Pune')).toBe('pune')
    expect(likelySite(SITES, 'Delhi Office, 2nd floor')).toBe('delhi')
    expect(
      likelySite([...SITES, { id: 'p2', name: 'Pune Plant 2', country: '' }], 'Pune'),
    ).toBeNull()
    expect(likelySite(SITES, 'P')).toBeNull()
    expect(likelySite(SITES, 'Total Pune')).toBeNull()
  })

  it('names the rows of a year without a form', () => {
    const sheet = sheetOf(['Date', 'Qty'], ['01/04/2012', 5], ['01/04/2025', 5])
    const { rows, formless } = build(sheet, layout(['@date', 'consumption']))
    expect(formless).toEqual([2])
    expect(rows.get(2025)).toHaveLength(1)
  })
})

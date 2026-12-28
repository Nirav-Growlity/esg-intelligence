import { describe, expect, it } from 'vitest'
import * as XLSX from 'xlsx'

import { applyAirportDistance, rowErrors } from '@/lib/ghg/bulk'
import type { FormConfig, FormField } from '@/lib/ghg/form-engine'

import {
  dayOrder,
  decimalMarks,
  isBlank,
  isScaled,
  readAmount,
  readDate,
  readHeadingMonth,
  readMonth,
  readTitleMonth,
  readYear,
  yearsInName,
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
  monthInTitles,
  otherUnits,
  sampleOf,
  scaledColumns,
  sheetFields,
  tripsAsked,
  undecidedAmount,
  undecidedDate,
  unnamedMonths,
  unusedColumns,
  viewFor,
  withoutNames,
  withoutRoutes,
  withUnits,
  withFreightDistance,
  withoutUnnamed,
  yearInFileName,
  yearInTitles,
} from './layout'
import { buildRows, type Choice, type Choices, LEAVE_OUT, likelySite, sheetGrid } from './rows'
import { movePoint, shift } from './units'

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

  it.each(['N.A.', 'n/a', 'NA', 'nil', 'None', '-', ''])('takes %j for nothing', (text) => {
    expect(isBlank(cell(text))).toBe(true)
    expect(readAmount(cell(text))).toBeNull()
  })

  it.each([
    ['for Oct 2024 in KM', { month: 10, year: 2024 }],
    ['nov24', { month: 11, year: 2024 }],
    ["Apr'25 (kWh)", { month: 4, year: 2025 }],
    ['Qty April', { month: 4 }],
    ['2024 Dec', { month: 12, year: 2024 }],
    ['Jan, FY 2025-26', { month: 1, year: 2026 }],
    ['31 Oct 2024', { month: 10, year: 2024 }],
    ['Apr', { month: 4 }],
  ])('finds the month in the heading %s', (text, found) => {
    expect(readHeadingMonth(cell(text))).toEqual(found)
  })

  it.each(['Apr-Jun 2025', 'Apr to Sep', 'Q1 total', 'Market', 'Decimals', 'Total kg'])(
    'finds no one month in the heading %s',
    (text) => {
      expect(readHeadingMonth(cell(text))).toBeNull()
    },
  )

  it('takes a title’s month, but not the day it was printed', () => {
    const titles = [
      'Power bill, May 2025',
      'Apr',
      'Printed 5 Dec 2025',
      'As on April 3, 2026',
      'Data may change',
    ]
    expect(titles.map(readTitleMonth)).toEqual([5, 4, null, null, null])
  })

  it('reads a shortened financial year in a name only', () => {
    const names = [
      'Sales Office - 23-24 Final.xlsx',
      'EMP commute 24-25 3.xlsx',
      'Fuel 2025.xlsx',
      'Report 29.01.2025',
      'Bills 11-12',
      'Bills 24-26',
    ]
    expect(names.map(yearsInName)).toEqual([['2023-24'], ['2024-25'], ['2025'], [], [], []])
    expect(yearsNamed(['Rows 23-24'])).toEqual([])
  })

  it.each([
    ['kg', 'Tonnes', -3],
    ['Kgs', 'kg', 0],
    ['Quintals', 'tonnes', -1],
    ['MT', 'kg', 3],
    ['Litres', 'm³', -3],
    ['MWh', 'kWh (Net CV)', 3],
    ['GJ', 'TJ', -3],
    ['kWh', 'MJ', null],
    ['kg', 'litres', null],
    ['lb', 'kg', null],
    ['kg', 'tonne.km', null],
    ['million litres', 'cubic metres', null],
    ['litres', 'Million litres', null],
    ['000 kg', 'tonnes', null],
    ['Nos', 'kg', null],
  ])('from %s to %s the decimal point moves %s places', (from, to, places) => {
    expect(shift(from, to)).toBe(places)
  })

  it('moves the decimal point of the number as it is written', () => {
    expect(movePoint(582.3, -3)).toBe(0.5823)
    expect(movePoint(580822.93, -3)).toBe(580.82293)
    expect(movePoint(1.1, 3)).toBe(1100)
    expect(movePoint(4e-7, -3)).toBe(4e-10)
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

  it('reads April to March with short years', () => {
    expect(yearsNamed(['Apr 19 to Mar 20', 'Apr 20  to Mar 21'])).toEqual(['2019-20', '2020-21'])
    expect(yearsNamed(['1 Apr 23 to 31 Mar 24'])).toEqual(['2023-24'])
    // From day to day.
    expect(yearsNamed(['Apr 19 to Mar 25', 'Apr 01 to Mar 31'])).toEqual([])
    const wide = sheetOf(['Fuel', 'Apr 19 to Mar 20', 'Apr 20 to Mar 21'], ['Diesel', 5, 6])
    expect(unnamedMonths(wide, layout(['type', '@month_amount', '@month_amount']))).toEqual([])
  })

  it('reads no month from a bare number above the headings', () => {
    for (const text of ['1.17', '10.86', '3296.6', '12']) expect(readTitleMonth(text)).toBeNull()
    expect(readTitleMonth('04-2025')).toBe(4)
    expect(readTitleMonth('4.2025')).toBe(4)
  })

  it('finds the one distance that freight was read without', () => {
    const freight = [
      { id: 'no_of_tonne', type: 'number' },
      { id: 'travel', type: 'number' },
    ] as FormField[]
    const use = layout(['no_of_tonne', '', ''])
    const one = sheetOf(['Qty in Kg', 'Distance [km]', 'tonne.km'], [5, 120, 0.6])
    expect(withFreightDistance(one, use, freight).uses).toEqual(['no_of_tonne', 'travel', ''])
    const two = sheetOf(['Qty in Kg', 'KM by sea', 'KM by road'], [5, 120, 40])
    expect(withFreightDistance(two, use, freight)).toEqual(use)
    expect(withFreightDistance(one, use, fields)).toEqual(use)
  })

  it('takes no year from titles that the file’s name contradicts', () => {
    const under = layout([''], { header: 1 })
    const factors = sheetOf(['CO2e factors 2022'], ['Plant'])
    expect(yearInTitles(factors, under, 'Scope 3 FY 2023-24.xlsx')).toBeNull()
    expect(yearInFileName('Scope 3 FY 2023-24.xlsx')).toBe('2023-24')
    const titled = sheetOf(['April 2024 to March 2025'], ['Plant'])
    expect(yearInTitles(titled, under, 'Fuel 2025.xlsx')).toBe('2024-25')
    // The day it was sent.
    expect(yearInTitles(factors, under, 'Transport 29.01.2025.xlsx')).toBe('2022')
    expect(yearInTitles(sheetOf(['Plant']), layout(['']), 'Transport 29.01.2025.xlsx')).toBeNull()
    expect(yearInFileName('Transport 29.01.2025.xlsx')).toBe('2025')
  })

  it('takes the amounts of a year from columns that are no months', () => {
    const uses = ['type', '@month_amount', '@month_amount']
    const use = layout(uses, { monthAmountsFill: 'consumption' })
    const trips = sheetOf(['Mode', 'Km for one month', 'Km for one year'], ['Car', 5, 60])
    expect(withoutUnnamed(trips, use)).toMatchObject({
      uses: ['type', '', 'consumption'],
      monthAmountsFill: '',
    })
    const other = sheetOf(['Mode', 'Out', 'Back'], ['Car', 5, 60])
    expect(withoutUnnamed(other, use)).toEqual(use)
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
      ['Total Packaging Ltd', 'Pune', 'Apr 2025', 5],
      ['Total Packaging Ltd', null, null, 5],
    )
    const kept = entriesOf(supplier, layout(['', '@site', '@date', 'consumption']), fields, NONE)
    expect(kept.entries.map((e) => e.row)).toEqual([2])
    expect(kept.totals).toEqual([3])

    const depot = sheetOf(
      ['Plant', 'Fuel', 'Unit', 'Qty'],
      ['Total Packaging Depot', 'LPG', 'kg', 5],
      ['Total Pune', null, 'kg', 5],
      ['Pune Total', 'LPG', 'kg', 5],
    )
    const found = entriesOf(depot, layout(['@site', 'type', 'unit', 'consumption']), fields, NONE)
    expect(found.entries.map((e) => e.site)).toEqual(['Total Packaging Depot'])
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
    expect(weigh('Weight (lbs)')).toEqual(new Map([[1, { wanted: 'Tonnes', written: 'lbs' }]]))
    expect(weigh('Weight', 'Waste in pounds').size).toBe(1)
    expect(weigh('Distance (km)').size).toBe(1)
    expect(weigh('Weight', 'Deliveries, distances in km').size).toBe(0)
    for (const same of ['Weight (MT)', 'Weight', 'Metric tons', 'Pounds or kg']) {
      expect(weigh(same).size).toBe(0)
    }
    // An exact step away.
    expect(weigh('Weight (kg)').size).toBe(0)
    expect(weigh('Weight', 'Waste in quintals').size).toBe(0)
    // Months in kg beside months in tonnes.
    const mixed = otherUnits(
      sheetOf(['Apr 2025 (kg)', 'May 2025 (MT)'], [2500, 3]),
      layout(['@month_amount', '@month_amount'], { monthAmountsFill: 'no_of_tonne' }),
      [...fields, tonnes],
    )
    expect([...mixed.keys()]).toEqual([1])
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

  it('takes the month beside a date it can’t read', () => {
    const sheet = sheetOf(
      ['Date', 'Month', 'kWh'],
      ['N.A.', 'Apr-25', 1],
      ['05/06/2025', 'Apr-25', 2],
      [null, 'May', 3],
      ['soon', null, 4],
    )
    const use = layout(['@date', '@month', 'consumption'])
    expect(periods(sheet, use, { year: '2025', month: '9' })).toEqual([
      [2025, 4],
      [2025, 6],
      [2025, 5],
      [null, null],
    ])
    expect(missing(sheet, use)).toMatchObject({ month: false, year: true })
    const dated = sheetOf(['Date', 'Month', 'kWh'], ['05/06/2025', 'June', 2])
    expect(missing(dated, use)).toMatchObject({ month: false, year: false })
  })

  it('reads the month among the words of a heading', () => {
    const sheet = sheetOf(['Plant', 'for Oct 2024 in KM', 'nov24', 'Dec'], ['Pune', 1, 2, 3])
    const use = layout(['@site', '@month_amount', '@month_amount', '@month_amount'], {
      monthAmountsFill: 'consumption',
    })
    expect(periods(sheet, use, { year: '2025' })).toEqual([
      [2024, 10],
      [2024, 11],
      [2025, 12],
    ])
    expect(unnamedMonths(sheet, use)).toEqual([])
  })

  it('makes one entry of each year that has its own column, in the month given for all', () => {
    const sheet = sheetOf(['Plant', '2023-24', '2024-25', 'FY 2025'], ['Pune', 10, 20, 30])
    const use = layout(['@site', '@month_amount', '@month_amount', '@month_amount'], {
      monthAmountsFill: 'consumption',
    })
    expect(periods(sheet, use, { month: '4' })).toEqual([
      [2023, 4],
      [2024, 4],
    ])
    expect(periods(sheet, use, { month: '2' })).toEqual([
      [2024, 2],
      [2025, 2],
    ])
    expect(missing(sheet, use).month).toBe(true)
    // It ends or begins in 2025.
    expect(unnamedMonths(sheet, use)).toEqual([3])

    const plain = sheetOf(['2024', '2025'], [10, 20])
    const both = layout(['@month_amount', '@month_amount'], { monthAmountsFill: 'consumption' })
    expect(periods(plain, both, { month: '4' })).toEqual([
      [2024, 4],
      [2025, 4],
    ])
    expect(missing(plain, both)).toMatchObject({ month: true, year: false })
    // Beside months a year is their sum.
    const months = sheetOf(['Apr 2025', 'May 2025', '2025'], [1, 2, 3])
    const three = layout(['@month_amount', '@month_amount', '@month_amount'], {
      monthAmountsFill: 'consumption',
    })
    expect(periods(months, three, { month: '4' })).toEqual([
      [2025, 4],
      [2025, 5],
    ])
  })

  describe('a month written once for its group of rows', () => {
    const use = layout(['@month', 'type', 'consumption'])
    const read = (...rows: Raw[][]) => {
      const { entries, totals, filled } = entriesOf(
        sheetOf(['Month', 'Fuel', 'Qty'], ...rows),
        use,
        fields,
        { ...NONE, year: '2025' },
      )
      return { months: entries.map((e) => [e.row, e.month]), totals, filled }
    }

    it('holds for the rows below it, but not for the sum of the group', () => {
      expect(
        read(
          ['Apr', 'Diesel', 10],
          [null, 'LPG', 20],
          [null, 'Diesel', 5],
          [null, null, 35],
          ['May', 'Diesel', 7],
          [null, 'LPG', 8],
          [null, null, 15],
        ),
      ).toEqual({
        months: [
          [2, 4],
          [3, 4],
          [4, 4],
          [6, 5],
          [7, 5],
        ],
        totals: [5, 8],
        filled: 3,
      })
      // A sum that names an item too stays open instead of counting for the month.
      expect(
        read(
          ['Apr', 'Diesel', 10],
          [null, 'LPG', 20],
          [null, 'LPG', 30],
          ['May', 'LPG', 3],
          [null, 'Diesel', 4],
        ).months,
      ).toEqual([
        [2, 4],
        [3, 4],
        [4, null],
        [5, 5],
        [6, 5],
      ])
    })

    it('leaves the gaps of a column open that says the same twice, or begins with a gap', () => {
      const same = read(['Apr', 'LPG', 1], ['Apr', 'LPG', 2], [null, 'LPG', 4], ['May', 'LPG', 9])
      expect(same).toMatchObject({ filled: 0 })
      expect(same.months[2]).toEqual([4, null])
      const late = read([null, 'LPG', 1], ['Apr', 'LPG', 2], [null, 'LPG', 4])
      expect(late.months).toEqual([
        [2, null],
        [3, 4],
        [4, null],
      ])
    })

    it('stands in a title row of its own too, and goes for sites and dates', () => {
      expect(read(['Apr', null, null], [null, 'LPG', 1], [null, 'Diesel', 3])).toMatchObject({
        months: [
          [3, 4],
          [4, 4],
        ],
        filled: 2,
      })
      const { entries } = entriesOf(
        sheetOf(
          ['Plant', 'Date', 'Qty'],
          ['Pune', '05/04/2025', 1],
          [null, null, 3],
          ['Delhi', '06/05/2025', 9],
          [null, '07/06/2025', 11],
        ),
        layout(['@site', '@date', 'consumption']),
        fields,
        NONE,
      )
      expect(entries.map((e) => [e.site, e.year, e.month])).toEqual([
        ['Pune', 2025, 4],
        ['Pune', 2025, 4],
        ['Delhi', 2025, 5],
        ['Delhi', 2025, 6],
      ])
    })
  })

  describe('tables side by side', () => {
    // Small and medium vehicles, each with a total of its own, under one plant and month.
    const sheet = sheetOf(
      ['Diesel used by vehicles', null, null, null, null, null],
      [null, null, 'Small (l)', null, null, 'Medium (kg)'],
      ['Plant', 'Month', 'Item', 'Qty', 'Item', 'Qty'],
      ['Pune', 'Apr-25', 'Van', 10, 'Truck', 100],
      ['Pune', 'May-25', 'Total', 10, 'Bus', 200],
      ['Pune', 'Jun-25', 'Van', 30, 'Total', 300],
    )
    const small = layout(['@site', '@month', '', 'consumption', '', ''], { header: 2 })
    const medium = layout(['@site', '@month', '', '', 'type', 'consumption'], { header: 2 })
    const rowsOf = (n: number) => {
      const both = [small, medium]
      return entriesOf(viewFor(sheet, both, n), both[n], fields, NONE).entries.map((e) => [
        e.month,
        e.cells.consumption?.value,
      ])
    }

    it('hides the cells of the other reads, so that their sums are not taken for its own', () => {
      expect(rowsOf(0)).toEqual([
        [4, 10],
        [6, 30],
      ])
      expect(rowsOf(1)).toEqual([
        [4, 100],
        [5, 200],
      ])
    })

    it('keeps the title over them all, but not the ones over the others', () => {
      const first = viewFor(sheet, [small, medium], 0)
      expect(texts(first).slice(0, 2)).toEqual([
        ['Diesel used by vehicles', '', '', '', '', ''],
        ['', '', 'Small (l)', '', '', ''],
      ])
      expect(viewFor(sheet, [small], 0)).toBe(sheet)
    })
  })

  it('takes no names for a number of people', () => {
    const people = { id: 'no_of_passenger', type: 'number', label: 'Persons' } as FormField
    const use = layout(['no_of_passenger', 'consumption'])
    const all = [...fields, people]
    const named = sheetOf(['Persons', 'km'], ['A Rao', 12], ['B Shah', 14], ['2', 3])
    expect(withoutNames(named, use, all).uses).toEqual(['', 'consumption'])
    const counted = sheetOf(['Persons', 'km'], ['2 staff', 12], [3, 14], ['N.A.', 3])
    expect(withoutNames(counted, use, all)).toBe(use)
  })

  it('reads no unit out of an address', () => {
    const use = layout(['type', 'consumption'], { header: 1 })
    const under = (title: string) =>
      withUnits(sheetOf([title, ''], ['Fuel', 'Qty'], ['LPG', 5]), use, fields).printed
    expect(under('Sunrise Foods, M G Road, T Nagar')).toEqual({})
    expect(under('GM Operations')).toEqual({})
    expect(under('Consumption (T)')).toEqual({ unit: 'T' })
    expect(under('Quantity in MT')).toEqual({ unit: 'MT' })
    expect(under('Fuel in litres of 2025')).toEqual({ unit: 'litres' })
  })

  it('takes no places under From and To for a period', () => {
    const use = layout(['@from', '@to', 'consumption'])
    const route = sheetOf(['From', 'To', 'km'], ['Pune', 'Delhi 110001', 12], ['Goa', '', 3])
    expect(withoutRoutes(route, use).uses).toEqual(['', '', 'consumption'])
    const bill = sheetOf(['From', 'To', 'kWh'], ['01/04/2025', '30/04/2025', 12], ['?', '?', 3])
    expect(withoutRoutes(bill, use)).toBe(use)
  })

  it('names the columns of numbers that no read takes', () => {
    const sheet = sheetOf(
      ['Sr', 'Year', 'Plant', 'Litres', 'Cost', 'Returned', 'Note'],
      [1, 2025, 'Pune', 10, 900, 0, 'ok'],
      [2, 2025, 'Delhi', 20, '1,800', 0, 7],
      [3, 2025, 'Goa', 30, 2700, 0, 'late'],
    )
    expect(unusedColumns(sheet, [layout(['', '', '@site', 'consumption', '', '', ''])])).toEqual([
      { column: 4, heading: 'Cost' },
    ])
    expect(unusedColumns(sheet, [])).toEqual([])
  })

  it('finds the month of a sheet in its name, else in its titles', () => {
    const at = (name: string, title: string) =>
      monthInTitles(
        { ...sheetOf([title], ['Plant', 'Qty'], ['Pune', 1]), name },
        layout(['@site', 'consumption'], { header: 1 }),
      )
    expect(at('Nov 24', 'Fuel for October')).toBe(11)
    expect(at('Sheet1', 'Fuel for October 2025')).toBe(10)
    expect(at('Sheet1', 'April 2025 to March 2026')).toBeNull()
    expect(at('Sheet1', 'Printed on 5 Dec 2025')).toBeNull()
  })

  it('asks whether a freight distance is one trip’s when it says total or trips stand beside it', () => {
    const freight: FormField[] = [
      { id: 'no_of_tonne', type: 'number', label: 'Tonnes' },
      { id: 'travel', type: 'number', label: 'Distance Travelled' },
    ]
    const ask = (headings: string[], count: Raw = 12) =>
      tripsAsked(
        sheetOf(headings, [5, 1200, count], [6, 900, 1]),
        layout(['no_of_tonne', 'travel', '']),
        freight,
      )
    expect(ask(['Weight', 'Total distance (km)', 'Remark'])).toBe('Total distance (km)')
    expect(ask(['Weight', 'Distance', 'No. of trips'])).toBe('Distance')
    expect(ask(['Weight', 'Distance', 'Number of vehicles'])).toBe('Distance')
    // One of each: the distance is that trip’s.
    expect(ask(['Weight', 'Distance', 'No. of trips'], 1)).toBeNull()
    // Numbers of the trips, no two alike; then how many there were.
    expect(ask(['Weight', 'Distance', 'Trip #'])).toBeNull()
    const often = sheetOf(['Weight', 'Distance', 'Trip #'], [5, 1200, 2], [6, 900, 2])
    const use = layout(['no_of_tonne', 'travel', ''])
    expect(tripsAsked(often, use, freight)).toBe('Distance')
    // The heading says it.
    expect(ask(['Weight', 'km/Trip', 'No. of trips'])).toBeNull()
    expect(tripsAsked(sheetOf(['Total km'], [5]), layout(['travel']), [freight[1]])).toBeNull()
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
      sheet,
      fields,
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
        rows: [2],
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

    const choices = new Map<string, Choice>([
      [first.words[0].key, { value: 'diesel', sure: false }],
    ])
    const second = build(sheet, layout(uses), { choices })
    // The unit is the list's own, written otherwise.
    expect(second.words.map((w) => [w.text.trim(), w.value, w.sure])).toEqual([
      ['HSD', 'diesel', false],
      ['Ltr', 'litres', true],
    ])
    expect(second.words[1].options.map((o) => o.value).sort()).toEqual(['kwh', 'litres'])
    expect(second.rows.get(2025)?.map(({ values }) => [values.type, values.unit])).toEqual([
      ['diesel', 'litres'],
      ['diesel', 'litres'],
    ])

    choices.set(second.words[1].key, { value: 'kwh', sure: true })
    const { rows } = build(sheet, layout(uses), { choices })
    expect(rows.get(2025)?.map(({ values }) => values.unit)).toEqual(['kwh', 'kwh'])
  })

  it('shows a unit taken from a heading, though it names its option', () => {
    const sheet = sheetOf(['Fuel', 'Qty (kg)'], ['LPG', 5])
    const { words, rows } = build(
      sheet,
      layout(['type', 'consumption'], { printed: { unit: 'kg' } }),
    )
    expect(words).toMatchObject([{ text: 'kg', from: 'heading', value: 'kg', sure: true }])
    expect(rows.get(2025)?.[0].values).toMatchObject({ unit: 'kg' })
  })

  it('asks when a name stands for several options, or for the unit of a row that gives none', () => {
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
        sheet,
        fields,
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
    expect(words.map((w) => [w.text, w.value, w.sure])).toEqual([
      ['Small car', null, false],
      ['MWh', 'kwh', true],
      ['', null, false],
    ])
    expect(rows.get(2025)?.map((r) => r.values.consumption)).toEqual([5000, 6])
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
    const [exact, other, unknown] = [
      ['India', 'Pune Plant'],
      ['India (national grid)', 'Pune Plant'],
      // Every site is in India, whichever this one is.
      ['India', 'Somewhere'],
    ].map(([label, plant]) =>
      buildRows({
        sheet: sheetOf(['Plant'], [plant, 1]),
        fields,
        entries: entriesOf(
          sheetOf(['Plant'], [plant, 1]),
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
      }).words.find((word) => word.field.id === 'type'),
    )
    expect(exact).toMatchObject({ text: 'India', from: 'site', value: 'c1', sure: true })
    expect(unknown).toMatchObject({ text: 'India', from: 'site', value: 'c1' })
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
      const sheet = sheetOf(['Pax', 'Km', 'From', 'To'], [2, km, 'bom', 'del'])
      const { rows } = buildRows({
        sheet,
        fields: sheetFields(flights),
        entries: entriesOf(sheet, use, sheetFields(flights), { ...NONE, year: '2025', month: '4' })
          .entries,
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

  describe('an amount in another unit than the form’s', () => {
    const made = (sheet: Sheet, use: Layout, choices: Choices = new Map()) => {
      const { words, rows } = build(sheet, use, { choices })
      return {
        words,
        rows: rows.get(2025)?.map(({ values }) => [values.unit, values.consumption]),
      }
    }

    it('is converted to the option an exact step away, digit by digit', () => {
      const sheet = sheetOf(
        ['Fuel', 'Unit', 'Qty'],
        ['LPG', 'MT', 0.0123],
        ['LPG', 'Kgs', 12.5],
        ['LPG', 'KL', 1.005],
      )
      const { rows, words } = made(sheet, layout(['type', 'unit', 'consumption']))
      expect(rows).toEqual([
        ['kg', 12.3],
        ['kg', 12.5],
        ['litres', 1005],
      ])
      expect(words.map((w) => [w.text, w.value, w.sure])).toEqual([
        ['MT', 'kg', true],
        ['Kgs', 'kg', true],
        ['KL', 'litres', true],
      ])
    })

    it('is converted by the unit in the heading, whichever way the option was found', () => {
      const sheet = sheetOf(['Fuel', 'Qty (MWh)'], ['Diesel (average biofuel blend)', 0.5])
      const use = layout(['type', 'consumption'], { printed: { unit: 'MWh' } })
      expect(made(sheet, use).rows).toEqual([['kwh', 500]])
      const [{ key }] = made(sheet, use).words
      const chosen = new Map([[key, { value: 'kwh', sure: false }]])
      expect(made(sheet, use, chosen).rows).toEqual([['kwh', 500]])
    })

    it('goes by the heading of its own column before a unit that stands beside another', () => {
      const sheet = sheetOf(['Fuel', 'Quantity', 'UoM', 'Qty (Kgs)'], ['LPG', 2, 'MT', 2000])
      const { rows, words } = made(sheet, layout(['type', '', 'unit', 'consumption']))
      expect(rows).toEqual([['kg', 2000]])
      expect(words).toMatchObject([{ text: 'Kgs', from: 'heading', value: 'kg', sure: true }])
      const same = sheetOf(['Fuel', 'UoM', 'Qty (Kgs)'], ['LPG', 'KG', 2000])
      expect(made(same, layout(['type', 'unit', 'consumption'])).words).toEqual([])
    })

    it('takes no unit from headings that name one each for two amounts', () => {
      const both = {
        ...form,
        fields: [...form.fields, { id: 'travel', type: 'number', label: 'Distance' }],
      }
      const sheet = sheetOf(['Fuel', 'Unit', 'Qty (kg)', 'Route (km)'], ['LPG', 'kg', 5, 90])
      const use = layout(['type', 'unit', 'consumption', 'travel'])
      const { words, rows } = buildRows({
        sheet,
        fields: sheetFields(both),
        entries: entriesOf(sheet, use, sheetFields(both), { ...NONE, year: '2025', month: '4' })
          .entries,
        grids: new Map([[2025, sheetGrid(both, SITES, 2025, LABELS)]]),
        layout: use,
        sites: SITES,
        siteId: 'pune',
        choices: new Map(),
      })
      expect(words).toEqual([])
      expect(rows.get(2025)?.[0].values).toMatchObject({ unit: 'kg', consumption: 5 })
    })

    it('stays as it is written where no exact step leads, for the person to put right', () => {
      const sheet = sheetOf(['Fuel', 'Unit', 'Qty'], ['LPG', 'lbs', 12])
      const use = layout(['type', 'unit', 'consumption'])
      const first = made(sheet, use)
      expect(first.words).toMatchObject([{ text: 'lbs', value: null }])
      expect(first.rows).toEqual([['lbs', 12]])
      const chosen = new Map([[first.words[0].key, { value: 'kg', sure: true }]])
      expect(made(sheet, use, chosen).rows).toEqual([['kg', '12 lbs']])
    })

    it('is a guess where two options are as near, and nobody’s where two are the same', () => {
      const wood = {
        ...form,
        fields: [
          type,
          {
            ...unit,
            options: {
              static: [
                { value: 'net', label: 'kWh (Net CV)' },
                { value: 'gross', label: 'kWh (Gross CV)' },
              ],
            },
          },
          form.fields[2],
        ],
      }
      const read = (text: string) => {
        const sheet = sheetOf(['Unit', 'Qty'], [text, 5])
        const use = layout(['unit', 'consumption'])
        return buildRows({
          sheet,
          fields: sheetFields(wood),
          entries: entriesOf(sheet, use, fields, { ...NONE, year: '2025', month: '4' }).entries,
          grids: new Map([[2025, sheetGrid(wood, SITES, 2025, LABELS)]]),
          layout: use,
          sites: SITES,
          siteId: 'pune',
          choices: new Map(),
        }).words.find((word) => word.field.id === 'unit')
      }
      expect(read('MWh')).toMatchObject({ value: 'net', sure: false })
      expect(read('kWh')).toMatchObject({ value: null, sure: false })
    })
  })

  describe('freight', () => {
    const freight = {
      fields: [
        {
          id: 'type',
          type: 'select',
          label: 'Type of Vehicle',
          options: {
            static: [
              { value: 'vans', label: 'Vans' },
              { value: 'hgv', label: 'HGV' },
            ],
          },
          validation: { required: true },
        },
        unit,
        {
          id: 'no_of_tonne',
          type: 'number',
          label: 'Tonnes',
          visibility: { conditions: [{ field: 'unit', value: ['km'], operator: 'notIn' }] },
        },
        { id: 'travel', type: 'number', label: 'Distance Travelled' },
      ],
      emissionFactors: {
        vans: {
          2025: { km: { label: 'km' }, miles: { label: 'miles' }, tkm: { label: 'tonne.km' } },
        },
        hgv: { 2025: { tkm: { label: 'tonne.km' } } },
      },
    } as unknown as FormConfig
    const carry = (sheet: Sheet, use: Layout) => {
      const all = sheetFields(freight)
      const withPrinted = withUnits(sheet, use, all)
      const { rows, words } = buildRows({
        sheet,
        fields: all,
        entries: entriesOf(sheet, withPrinted, all, { ...NONE, year: '2025', month: '4' }).entries,
        grids: new Map([[2025, sheetGrid(freight, SITES, 2025, LABELS)]]),
        layout: withPrinted,
        sites: SITES,
        siteId: 'pune',
        choices: new Map(),
      })
      return {
        words: words.map((w) => [w.text, w.value]),
        rows: rows.get(2025)?.map(({ values: v }) => [v.unit, v.no_of_tonne, v.travel]),
      }
    }

    it('takes a unit column for the weight’s, and the weight times the distance as its unit', () => {
      expect(
        carry(
          sheetOf(
            ['Vehicle', 'Weight', 'Unit', 'Distance (km)'],
            ['HGV', 25600, 'KG', 1400],
            ['Vans', 3.2, 'MT', 80],
            ['HGV', 900, 'lbs', 70],
          ),
          layout(['type', 'no_of_tonne', 'unit', 'travel']),
        ),
      ).toEqual({
        words: [],
        rows: [
          ['tkm', 25.6, 1400],
          ['tkm', 3.2, 80],
          ['tkm', '900 lbs', 70],
        ],
      })
    })

    it('converts the weight by its heading or title', () => {
      const use = layout(['type', 'no_of_tonne', 'travel'], { header: 1 })
      const rows = [['tkm', 1.5, 60]]
      const weigh = (title: string, heading: string) =>
        carry(sheetOf([title], ['Vehicle', heading, 'Distance'], ['HGV', 1500, 60]), use)
      expect(weigh('Dispatches', 'Weight (kg)')).toEqual({ words: [], rows })
      expect(weigh('Dispatches in kg', 'Weight')).toEqual({ words: [], rows })
    })

    it('asks what a distance in miles is, and never counts it as km', () => {
      const { words, rows } = carry(
        sheetOf(['Vehicle', 'Tonnes', 'Miles'], ['HGV', 2, 60]),
        layout(['type', 'no_of_tonne', 'travel']),
      )
      expect(words).toEqual([['Miles', null]])
      expect(rows).toEqual([[null, 2, 60]])
    })

    it('goes by the distance alone when the sheet has no weight', () => {
      expect(
        carry(sheetOf(['Vehicle', 'Distance (km)'], ['Vans', 80]), layout(['type', 'travel'])),
      ).toEqual({ words: [['km', 'km']], rows: [['km', null, 80]] })
    })
  })

  it('takes kilometres for a passenger’s where only those are offered, to be checked', () => {
    const train = {
      fields: [
        {
          ...unit,
          options: { static: [{ value: 'passenger_km', label: 'passenger.km' }] },
        },
        { id: 'travel', type: 'number', label: 'Kilometers Travelled' },
      ],
      emissionFactors: {},
    } as unknown as FormConfig
    const ride = (heading: string) => {
      const sheet = sheetOf([heading], [60])
      const use = layout(['travel'])
      const { words } = buildRows({
        sheet,
        fields: sheetFields(train),
        entries: entriesOf(sheet, use, sheetFields(train), { ...NONE, year: '2025', month: '4' })
          .entries,
        grids: new Map([[2025, sheetGrid(train, SITES, 2025, LABELS)]]),
        layout: use,
        sites: SITES,
        siteId: 'pune',
        choices: new Map(),
      })
      return words.map((w) => [w.text, w.value, w.sure])
    }
    expect(ride('Distance (km)')).toEqual([['km', 'passenger_km', false]])
    expect(ride('Distance')).toEqual([['', null, false]])
  })

  it('takes the first source of a factor when the sheet gives none, to be checked', () => {
    const grid = {
      fields: [
        type,
        unit,
        {
          id: 'source',
          type: 'select',
          label: 'Emission Factor Source',
          options: { resolver: 'getAvailableSources', dependsOn: ['type', 'unit'] },
          validation: { required: true },
        },
        form.fields[2],
      ],
      emissionFactors: {
        lpg: {
          2025: {
            kg: { label: 'kg', source: { defra: { name: 'DEFRA' }, epa: { name: 'US EPA' } } },
          },
        },
      },
    } as unknown as FormConfig
    const sheet = sheetOf(['Fuel', 'Unit', 'Qty'], ['LPG', 'kg', 5])
    const use = layout(['type', 'unit', 'consumption'])
    const { words, rows } = buildRows({
      sheet,
      fields: sheetFields(grid),
      entries: entriesOf(sheet, use, fields, { ...NONE, year: '2025', month: '4' }).entries,
      grids: new Map([[2025, sheetGrid(grid, SITES, 2025, LABELS)]]),
      layout: use,
      sites: SITES,
      siteId: 'pune',
      choices: new Map(),
    })
    expect(words).toMatchObject([{ text: '', value: 'defra', sure: false }])
    expect(rows.get(2025)?.[0].values.source).toBe('defra')
  })

  it('makes no entry of a word that is left out, and asks nothing more about its rows', () => {
    const sheet = sheetOf(
      ['Fuel', 'Unit', 'Qty'],
      ['Walking', 'steps', 5],
      ['LPG', 'kg', 6],
      ['walking', 'steps', 7],
    )
    const use = layout(['type', 'unit', 'consumption'])
    const [{ key }] = build(sheet, use).words
    const choices = new Map([[key, { value: LEAVE_OUT, sure: true }]])
    const { rows, words, skipped } = build(sheet, use, { choices })
    expect(rows.get(2025)?.map((row) => row.rows)).toEqual([[3]])
    expect(skipped).toEqual([2, 4])
    expect(words).toMatchObject([
      { text: 'Walking', value: LEAVE_OUT, sure: true, rows: new Set([2, 4]) },
    ])
  })

  it('takes N.A. for a missing answer, not for a word', () => {
    const { words, rows } = build(
      sheetOf(['Fuel', 'Unit', 'Qty', 'Note'], ['N.A.', 'kg', 5, '-']),
      layout(['type', 'unit', 'consumption', 'remark']),
    )
    expect(words).toMatchObject([{ text: '', value: null }])
    expect(rows.get(2025)?.[0].values).toMatchObject({ type: null, remark: null })
  })

  it('never puts a blank site on the site chosen for all', () => {
    const { rows } = build(sheetOf(['Plant', 'Qty'], [null, 5]), layout(['@site', 'consumption']), {
      siteId: 'pune',
    })
    expect(rows.get(2025)?.[0].values.site).toBeNull()
  })

  it('suggests the one site a name can mean', () => {
    const { words, rows } = build(
      sheetOf(['Plant', 'Qty'], ['Pune Plant, gate 2', 5], ['RLGB', 6]),
      layout(['@site', 'consumption']),
    )
    const named = words.filter((w) => w.field.id === 'site')
    expect(named.map((w) => [w.text, w.value, w.sure])).toEqual([
      ['Pune Plant, gate 2', 'pune', false],
      ['RLGB', null, false],
    ])
    expect(rows.get(2025)?.map(({ values }) => values.site)).toEqual(['pune', null])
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

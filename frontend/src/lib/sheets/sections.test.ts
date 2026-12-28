import { describe, expect, it } from 'vitest'

import type { Sheet } from './file'
import { hasNoAmounts, isPivot, sectionsOf } from './sections'

type Raw = string | number | null

/** Rows by their numbers in the file, so that gaps can be made. */
function sheetOf(rows: Record<number, Raw[]>): Sheet {
  const width = Math.max(...Object.values(rows).map((row) => row.length))
  return {
    name: 'Stores',
    width,
    rows: Object.entries(rows).map(([number, row]) => ({
      number: Number(number),
      cells: Array.from({ length: width }, (_, c) => {
        const value = row.at(c) ?? null
        return { text: value === null ? '' : String(value), value }
      }),
    })),
  }
}
const numbers = (sheet: Sheet) => sectionsOf(sheet).map((part) => part.rows.map((r) => r.number))

describe('the tables of a sheet', () => {
  it('begins one where the headings are said again with other columns', () => {
    const sheet = sheetOf({
      1: ['Packaging 2025, weights in kg'],
      3: ['S.No', 'Month', 'Item', 'Qty', 'Total kgs'],
      4: [1, 'Jan', 'Carton', 10, 5.5],
      5: [2, 'Jan', 'Tape', 20, 1.5],
      7: ['S.No', 'GRN No', 'Month', 'Item', 'Total wight'],
      8: [1, 'G-77', 'Feb', 'Carton', 7],
      9: [2, 'G-78', 'Feb', 'Pallet', 9],
    })
    expect(numbers(sheet)).toEqual([
      [1, 3, 4, 5],
      [1, 7, 8, 9],
    ])
    expect(sectionsOf(sheet)[1]).toMatchObject({ name: 'Stores', width: 5 })
  })

  it('goes on where the same headings stand on the next page', () => {
    const sheet = sheetOf({
      1: ['Date', 'Fuel', 'Litres'],
      2: ['01/04/2025', 'Diesel', 10],
      4: ['Date', 'Fuel', 'Litres'],
      5: ['02/04/2025', 'Diesel', 20],
    })
    expect(numbers(sheet)).toEqual([[1, 2, 5]])
  })

  it('gives a table the title that stands over it, also under the same headings', () => {
    const sheet = sheetOf({
      1: ['Year 2025'],
      2: ['Diesel'],
      3: ['Month', 'Plant', 'Litres'],
      4: ['Apr', 'Pune', 10],
      5: ['Total', null, 10],
      6: ['Petrol'],
      7: ['Month', 'Plant', 'Litres'],
      8: ['Apr', 'Pune', 30],
    })
    expect(numbers(sheet)).toEqual([
      [1, 2, 3, 4, 5],
      [1, 2, 6, 7, 8],
    ])
  })

  it('begins one after a gap, when it has headings of its own', () => {
    const sheet = sheetOf({
      1: ['Month', 'Diesel (l)'],
      2: ['Apr', 10],
      3: ['May', 12],
      6: ['Vehicles'],
      7: ['Vehicle', 'Kilometres'],
      8: ['Van', 900],
    })
    expect(numbers(sheet)).toEqual([
      [1, 2, 3],
      [6, 7, 8],
    ])
  })

  it('parts a table without headings from the one below it', () => {
    const sheet = sheetOf({
      1: [1, 'Sep', 'Rod', 10],
      2: [2, 'Sep', 'Bar', 20],
      3: [3, 'Oct', 'Rod', 30],
      6: ['S.No', 'Month', 'Product', 'Received'],
      7: [1, 'Jan', 'Rod', 40],
    })
    expect(numbers(sheet)).toEqual([
      [1, 2, 3],
      [6, 7],
    ])
    // What a sheet says of itself is no table.
    const cover = sheetOf({
      1: ['Turnover', 500],
      3: ['S.No', 'Month', 'Product', 'Received'],
      4: [1, 'Jan', 'Rod', 40],
    })
    expect(sectionsOf(cover)).toEqual([cover])
  })

  it('takes a heading of two lines for one', () => {
    const sheet = sheetOf({
      1: ['Exports'],
      2: ['Inv. No', 'Country', 'Distance to port', 'Distance by sea'],
      4: ['Inv. Date', 'Batch', 'Distance to port', 'Distance by sea'],
      5: ['A-1', 'Nepal', 900, 30],
    })
    expect(sectionsOf(sheet)).toEqual([sheet])
  })

  it('keeps together what only looks like two tables', () => {
    const gaps = sheetOf({
      1: ['Plant', 'Fuel', 'Note', 'Qty'],
      2: ['Pune', 'Diesel', 'ok', 5],
      // A row without its amount, and groups with blank lines between them.
      4: ['Delhi', 'Diesel', 'late', null],
      5: ['Delhi', 'LPG', 'late', 6],
      7: ['Goa', 'LPG', 'ok', null],
      8: ['Goa', 'Diesel', 'ok', 7],
    })
    expect(sectionsOf(gaps)).toEqual([gaps])
    const lines = sheetOf({
      1: ['Plant', 'Small', 'Medium'],
      2: ['', 'Litres', 'Kilos'],
      3: ['Pune', 5, 6],
    })
    expect(sectionsOf(lines)).toEqual([lines])
    const grouped = sheetOf({
      1: ['Date', 'Vehicle', 'Route', 'Km', 'Litres'],
      2: ['01/04/2025', 'Van', 'North', 10, 1],
      4: ['Depot: Pune', 'April'],
      5: ['02/04/2025', 'Bus', 'South', 20, 2],
    })
    expect(sectionsOf(grouped)).toEqual([grouped])
  })
})

it('knows a pivot table by its first column', () => {
  expect(isPivot(sheetOf({ 3: ['Row Labels', 'Sum of Total'], 4: ['Pune', 5] }))).toBe(true)
  expect(isPivot(sheetOf({ 1: ['Sum of Qty'], 2: ['Pune', 5], 3: ['Grand Total', 5] }))).toBe(true)
  expect(isPivot(sheetOf({ 1: ['Plant', 'Sum of Qty'], 2: ['Pune', 5] }))).toBe(false)
  // Beside a register.
  expect(
    isPivot(sheetOf({ 1: ['Plant', 'Qty', null, 'Row Labels'], 2: ['Pune', 5, null, 'Pune'] })),
  ).toBe(false)
})

describe('a sheet without amounts', () => {
  it('holds words, years, row numbers and zeros only', () => {
    const template = sheetOf({
      1: ['Year', 2025],
      3: ['S.No', 'Plant', 'Litres', 'Cost'],
      4: [1, 'Pune', null, 0],
      5: [2, 'Delhi', 'N.A.', 0],
      6: [3, 'Goa', '-', 0],
    })
    expect(hasNoAmounts(template)).toBe(true)
  })

  it('is none with one number, or an amount among words', () => {
    expect(hasNoAmounts(sheetOf({ 1: ['Plant', 'Qty'], 2: ['Pune', 2] }))).toBe(false)
    expect(hasNoAmounts(sheetOf({ 1: ['Plant', 'Qty'], 2: ['Pune', '1,200.5'] }))).toBe(false)
    for (const text of ['1200 kWh', '35601/3767Unit', '₹ 5,000']) {
      expect(hasNoAmounts(sheetOf({ 1: ['Plant', 'Meter'], 2: ['Pune', text] }))).toBe(false)
    }
  })
})

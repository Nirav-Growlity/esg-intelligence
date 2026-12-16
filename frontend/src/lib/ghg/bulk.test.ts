import { describe, expect, it } from 'vitest'

import { distanceKm, loadAirports } from './airports'
import {
  airportColumns,
  applyAirportDistance,
  applyTravelRule,
  cellValue,
  gridConfig,
  hasPeriodColumns,
  importFields,
  matchOption,
  parseNumber,
  parsePeriod,
  periodFields,
  rowErrors,
  rowsFromSheet,
  setCell,
  templateFields,
  templateFileName,
} from './bulk'
import type { FormConfig, FormField } from './form-engine'

const type: FormField = {
  id: 'type',
  type: 'select',
  label: 'Type',
  options: {
    static: [
      { value: 'diesel_car', label: 'Diesel car', group: 'Cars' },
      { value: 'bus', label: 'Bus' },
    ],
  },
  validation: { required: true },
  resetOnChange: ['unit'],
}
const unit: FormField = {
  id: 'unit',
  type: 'select',
  label: 'Unit',
  options: { resolver: 'getAvailableUnits', dependsOn: ['type'] },
  validation: { required: true },
}
const consumption: FormField = {
  id: 'consumption',
  type: 'number',
  label: 'Distance Travelled',
  visibility: { conditions: [{ field: 'unit', operator: 'notEquals', value: 'passenger_km' }] },
}
const travel: FormField = { id: 'travel', type: 'number', label: 'Distance Travelled' }

const form: FormConfig = {
  fields: [
    type,
    unit,
    consumption,
    travel,
    { id: 'remark', type: 'text', label: 'Remarks' },
    { id: 'origin_airport', type: 'airport_autocomplete', hideInExcel: true },
    { id: 'supporting_document', type: 'file' },
    { id: 'route', type: 'widget' },
  ],
  emissionFactors: {
    diesel_car: { '2025': { km: { label: 'km' }, miles: { label: 'miles' } } },
    bus: { '2025': { passenger_km: { label: 'passenger.km' } } },
  },
}
const now = { year: 2025, month: 6 }
const config = gridConfig(form, periodFields(2025, { year: 'Year', month: 'Month' }, now))

describe('columns', () => {
  it('leaves out widgets, files and fields hidden in Excel', () => {
    expect(importFields(form).map((f) => f.id)).toEqual([
      'type',
      'unit',
      'consumption',
      'travel',
      'remark',
    ])
  })

  it('puts Year and Month first and stops months at the current one', () => {
    expect(config.fields.slice(0, 2).map((f) => f.id)).toEqual(['year', 'month'])
    expect(config.fields[1].options?.static).toHaveLength(6)
    expect(
      periodFields(2024, { year: 'Year', month: 'Month' }, now)[1].options?.static,
    ).toHaveLength(12)
  })
})

describe('matchOption', () => {
  it('matches value, label and group forms ignoring case', () => {
    const options = type.options?.static ?? []
    expect(matchOption(type, options, 'DIESEL_CAR')).toBe('diesel_car')
    expect(matchOption(type, options, 'diesel car')).toBe('diesel_car')
    expect(matchOption(type, options, 'Diesel car (Cars)')).toBe('diesel_car')
    expect(matchOption(type, options, 'Cars - Diesel car')).toBe('diesel_car')
    expect(matchOption(type, options, 'Tram')).toBe('Tram')
  })

  it('reads month names and numbers', () => {
    const month = config.fields[1]
    expect(matchOption(month, month.options?.static ?? [], 'march')).toBe('3')
    expect(matchOption(month, month.options?.static ?? [], '03')).toBe('3')
  })

  it('stores any passenger unit as passenger_km', () => {
    expect(matchOption(unit, [], 'Passenger.km')).toBe('passenger_km')
  })
})

describe('cell values', () => {
  it('waits for the year before listing months and for the month before the type', () => {
    expect(cellValue(config, config.fields[1], {}, 'Mar', 2025)).toBe('Mar')
    expect(cellValue(config, config.fields[1], { year: '2025' }, 'Mar', 2025)).toBe('3')
    expect(cellValue(config, type, { year: '2025' }, 'Bus', 2025)).toBe('Bus')
    expect(cellValue(config, type, { year: '2025', month: '3' }, 'Bus', 2025)).toBe('bus')
  })

  it('empties the template placeholder and parses numbers', () => {
    expect(cellValue(config, type, {}, 'N/A - Not applicable for this selection', 2025)).toBeNull()
    expect(parseNumber('1,234.5')).toBe(1234.5)
    expect(parseNumber('abc')).toBeNull()
    expect(parseNumber('')).toBeNull()
  })

  it('resets dependants and clears fields that became hidden', () => {
    const row = { type: 'diesel_car', unit: 'km', consumption: 12 }
    expect(setCell(config, row, type, 'bus', 2025)).toMatchObject({ type: 'bus', unit: null })
    expect(setCell(config, row, unit, 'passenger_km', 2025)).toMatchObject({ consumption: null })
  })
})

describe('parsePeriod', () => {
  it.each([
    ['Mar 2026', { month: '3', year: '2026' }],
    ['March-26', { month: '3', year: '2026' }],
    ['sept/2025', { month: '9', year: '2025' }],
    ['3/2026', { month: '3', year: '2026' }],
    ['12-25', { month: '12', year: '2025' }],
    ['13/2026', null],
    ['Foo 2026', null],
    ['Mar', null],
  ])('%s', (text, expected) => {
    expect(parsePeriod(text)).toEqual(expected)
  })
})

describe('distance rules', () => {
  it('keeps a passenger-km distance in travel and any other in consumption', () => {
    expect(applyTravelRule({ unit: 'passenger_km', consumption: 5, travel: null })).toEqual({
      unit: 'passenger_km',
      consumption: null,
      travel: 5,
    })
    expect(applyTravelRule({ unit: 'km', consumption: null, travel: 7 })).toEqual({
      unit: 'km',
      consumption: 7,
      travel: null,
    })
    expect(applyTravelRule({ unit: 'km', consumption: 1 })).toEqual({ unit: 'km', consumption: 1 })
  })

  it('writes the rounded airport distance to travel and consumption', async () => {
    const row = { origin_airport: 'BOM', destination_airport: 'DEL', travel: null }
    const fixed = (km: number | null) => () => Promise.resolve(km)
    expect(await applyAirportDistance(row, fixed(1137.6))).toMatchObject({
      travel: 1138,
      consumption: 1138,
    })
    expect(await applyAirportDistance({ ...row, travel: 0 }, fixed(1137.6))).toMatchObject({
      travel: 1138,
    })
    expect(await applyAirportDistance({ ...row, travel: 5 }, fixed(1137.6))).toMatchObject({
      travel: 5,
    })
    expect(await applyAirportDistance(row, fixed(null))).toBe(row)
    expect(await applyAirportDistance(row, fixed(0))).toBe(row)
    expect(await applyAirportDistance({ origin_airport: 'BOM', travel: null }, fixed(1))).toEqual({
      origin_airport: 'BOM',
      travel: null,
    })
  })

  it('applies the real airport distance, codes trimmed and upper-cased', async () => {
    await loadAirports()
    const row = { origin_airport: ' del', destination_airport: 'LHR ', travel: null }
    expect(await applyAirportDistance(row, distanceKm)).toMatchObject({
      origin_airport: ' del',
      travel: 6732,
      consumption: 6732,
    })
    expect(
      await applyAirportDistance(
        { air_origin: 'BOM', air_destination: 'DEL', travel: null },
        distanceKm,
      ),
    ).toMatchObject({ travel: 1137, consumption: 1137 })
    const unknown = { origin_airport: 'ZZZ', destination_airport: 'DEL', travel: null }
    expect(await applyAirportDistance(unknown, distanceKm)).toBe(unknown)
  }, 30_000)
})

describe('rowsFromSheet', () => {
  it('matches headers by label, uses each column once and skips blank rows', () => {
    const rows = rowsFromSheet(
      config,
      [
        ['Year *', 'Month *', 'Type *', 'Unit *', 'Distance Travelled', 'Distance Travelled'],
        ['2025', 'Mar', 'Bus', 'passenger.km', '1,200', null],
        [null, null, null, null, null, null],
        ['2025', 'Apr 2025', 'diesel car', 'km', null, '80'],
      ],
      2025,
    )
    expect(rows).toHaveLength(2)
    expect(rows[0]).toMatchObject({
      year: '2025',
      month: '3',
      type: 'bus',
      unit: 'passenger_km',
      consumption: null,
      travel: 1200,
    })
    expect(rows[1]).toMatchObject({ month: '4', type: 'diesel_car', consumption: 80, travel: null })
  })

  it('reads the airport columns the template leaves out', () => {
    const rows = rowsFromSheet(
      config,
      [
        ['Year', 'Month', 'Type', 'Origin Airport', 'Destination Airport'],
        ['2025', 'Mar', 'Bus', 'BOM', 'DEL'],
        ['2025', 'Mar', 'Bus', null, null],
      ],
      2025,
      airportColumns({
        ...form,
        fields: [
          ...form.fields,
          {
            id: 'destination_airport',
            type: 'airport_autocomplete',
            label: 'Destination Airport',
            hideInExcel: true,
          },
        ].map((f) => (f.id === 'origin_airport' ? { ...f, label: 'Origin Airport' } : f)),
      }),
    )
    expect(rows[0]).toMatchObject({ origin_airport: 'BOM', destination_airport: 'DEL' })
    expect(rows[1]).toMatchObject({ origin_airport: null, destination_airport: null })
    expect(config.fields.some((f) => f.id === 'origin_airport')).toBe(false)
  })
})

describe('row checks', () => {
  it('reports the visible columns only', () => {
    expect(rowErrors(config, { year: '2025', month: '3' }, 2025)).toEqual({
      type: 'Type is required',
      unit: 'Unit is required',
    })
  })
})

it('names the template after the question', () => {
  expect(templateFileName('Q1', 2025)).toBe('Q1 - Stationary Combustion (2025).xlsx')
})

describe('GHG Protocol templates', () => {
  const methodField = (id: string, methodology: string, extra: object = {}): FormField => ({
    id,
    type: 'number',
    label: id,
    visibility: {
      conditions: [{ field: 'methodology', operator: 'equals', value: methodology }],
      ...extra,
    },
  })
  const protocol: FormConfig = {
    fields: [
      { id: 'methodology', type: 'select', label: 'Select Methodology' },
      methodField('consumption', 'average_data_method'),
      methodField('sb_purchase_value', 'spend_based_method'),
      { id: 'remark', type: 'text', label: 'Remark' },
    ],
    emissionFactors: {},
  }

  it('has no Year and Month columns and only the methodology fields', () => {
    expect(hasPeriodColumns('C1')).toBe(false)
    expect(hasPeriodColumns('Q6')).toBe(true)
    expect(gridConfig(protocol, [], 'spend_based_method').fields.map((f) => f.id)).toEqual([
      'sb_purchase_value',
      'remark',
    ])
  })

  it('names the template after the category and methodology', () => {
    expect(templateFileName('C1', 2025, 'spend_based_method')).toBe('C1_Spend_Based_Method.xlsx')
    expect(templateFileName('C15', 2025, 'investmentspecific_method')).toBe(
      'C15_Investmentspecific_Method.xlsx',
    )
    expect(templateFileName('C5', 2025, 'waste_specific_method')).toBe(
      'C5_Waste_Type_Specific_Method.xlsx',
    )
    expect(templateFileName('C14', 2025, 'franchise_specific_method')).toBe(
      'C14_Average_Data_Method.xlsx',
    )
    expect(templateFileName('C11', 2025)).toBe('C11_Direct_Use_Phase_Emissions.xlsx')
  })

  it('names and narrows the C6 distance template by travel category', () => {
    expect(templateFileName('C6', 2025, 'distance_based_method', 'hotel')).toBe(
      'C6_Distance_Based_Method_Hotel.xlsx',
    )
    expect(templateFileName('C6', 2025, 'spend_based_method', 'hotel')).toBe(
      'C6_Spend_Based_Method.xlsx',
    )
    const travel = (id: string, category: string): FormField => ({
      id,
      type: 'number',
      visibility: {
        conditions: [
          { field: 'travel_category', operator: '===', value: category },
          { field: 'methodology', operator: 'equals', value: 'distance_based_method' },
        ],
      },
    })
    const fields = [
      travel('travel', 'air'),
      travel('hotel_nights', 'hotel'),
      { id: 'remark', type: 'text' },
    ]
    expect(templateFields(fields, 'hotel').map((f) => f.id)).toEqual(['hotel_nights', 'remark'])
    expect(templateFields(fields, null)).toHaveLength(3)
  })
})

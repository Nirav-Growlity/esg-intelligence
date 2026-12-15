import { describe, expect, it } from 'vitest'

import {
  autoSelections,
  availableSources,
  conditionsHold,
  fieldOptions,
  type FormConfig,
  type FormField,
  isRequired,
  isVisible,
  resetsFor,
  resolveDependsOn,
  selectText,
  validate,
} from './form-engine'

const type: FormField = {
  id: 'type',
  type: 'select',
  label: 'Name of Country',
  options: {
    static: [
      { value: 'country_india', label: 'India' },
      { value: 'country_usa', label: 'USA' },
    ],
  },
  validation: { required: true, requiredMessage: 'Please select a Name of Country' },
  resetOnChange: ['unit', 'source', 'consumption'],
}
const unit: FormField = {
  id: 'unit',
  type: 'select',
  label: 'Unit of Measurement',
  options: { resolver: 'getAvailableUnits', dependsOn: ['type'] },
  validation: { required: true },
  resetOnChange: ['source', 'consumption'],
}
const source: FormField = {
  id: 'source',
  type: 'select',
  label: 'Emission Factor Source',
  options: { resolver: 'getAvailableSources', dependsOn: ['type', 'unit'] },
  validation: { required: true },
  visibility: { conditions: [{ field: 'unit', operator: 'isNotEmpty' }] },
}
const consumption: FormField = {
  id: 'consumption',
  type: 'number',
  label: 'Consumption',
  validation: { required: true, requiredMessage: 'Consumption is required', min: 0 } as never,
}

const config: FormConfig = {
  fields: [type, unit, source, consumption],
  emissionFactors: {
    country_india: {
      '2025': {
        kwh: {
          label: 'kWh',
          source: {
            cadi: { name: 'CaDI 2026', factor: '0.70903' },
            cea: { name: 'CEA 2025-26', factor: '0.71', applicableMonths: ['Apr', 'May'] },
          },
        },
      },
    },
    COUNTRY_USA: {
      '2025': { kwh: { label: 'kWh', source: { cadi: { name: 'CaDI', factor: '1' } } } },
    },
  },
}

describe('conditions', () => {
  const values = { a: 'x', b: '', methodology: 'Average_Data' }
  it.each([
    [{ field: 'a', operator: 'equals', value: 'x' }, true],
    [{ field: 'a', operator: '===', value: 'X' }, false],
    [{ field: 'methodology', operator: 'equals', value: 'average_data' }, true],
    [{ field: 'a', operator: 'in', value: ['x', 'y'] }, true],
    [{ field: 'a', operator: 'in', value: 'x' }, false],
    [{ field: 'a', operator: 'notIn', value: ['y'] }, true],
    [{ field: 'a', operator: 'notIn', value: ['x'] }, false],
    [{ field: 'b', operator: 'isNotEmpty' }, false],
    [{ field: 'a', operator: 'isNotEmpty' }, true],
    [{ field: 'a', operator: 'notEquals', value: 'y' }, true],
    [{ field: 'a', operator: 'contains', value: 'x' }, false],
  ])('%o is %s', (condition, expected) => {
    expect(conditionsHold([condition], values)).toBe(expected)
  })

  it('ANDs every condition', () => {
    expect(
      conditionsHold(
        [
          { field: 'a', operator: 'equals', value: 'x' },
          { field: 'b', operator: 'isNotEmpty' },
        ],
        values,
      ),
    ).toBe(false)
  })
})

describe('visibility', () => {
  it('shows the source once a unit is chosen', () => {
    expect(isVisible(config, source, { type: 'country_india' }, 2025)).toBe(false)
    expect(isVisible(config, source, { type: 'country_india', unit: 'kwh' }, 2025)).toBe(true)
  })

  it('hides a field marked hidden', () => {
    expect(
      isVisible(config, { id: 'x', type: 'text', visibility: { hidden: true } }, {}, 2025),
    ).toBe(false)
  })

  it('reads the airport resolvers from the values the form opened with', () => {
    const travel: FormField = {
      id: 'travel',
      type: 'number',
      visibility: { resolver: 'isEditingHistoricalEntry' },
    }
    expect(isVisible(config, travel, {}, 2025, { defaultValues: {} })).toBe(false)
    expect(isVisible(config, travel, {}, 2025, { defaultValues: { id: 1 } })).toBe(true)
    expect(
      isVisible(config, travel, {}, 2025, { defaultValues: { id: 1, origin_airport: 'BOM' } }),
    ).toBe(false)
  })

  it('treats an empty option list from a tree resolver as visible, as JavaScript does', () => {
    const field: FormField = { id: 'x', type: 'select', visibility: { resolver: 'getClasses' } }
    expect(isVisible(config, field, {}, 2025)).toBe(true)
  })

  it('needs more than one source for hasMultipleSources', () => {
    const field: FormField = {
      id: 'source',
      type: 'select',
      options: { resolver: 'getAvailableSources', dependsOn: ['type', 'unit'] },
      visibility: { resolver: 'hasMultipleSources' },
    }
    expect(isVisible(config, field, { type: 'country_india', unit: 'kwh' }, 2025)).toBe(true)
    expect(isVisible(config, field, { type: 'COUNTRY_USA', unit: 'kwh' }, 2025)).toBe(false)
  })
})

describe('dependent options', () => {
  it('lists units of the context, matching the key in any case', () => {
    expect(fieldOptions(config, unit, { type: 'country_india' }, 2025)).toEqual([
      { value: 'kwh', label: 'kWh' },
    ])
    expect(fieldOptions(config, unit, { type: 'country_usa' }, 2025)).toHaveLength(1)
    expect(fieldOptions(config, unit, {}, 2025)).toEqual([])
    expect(fieldOptions(config, unit, { type: 'country_india' }, 2026)).toEqual([])
  })

  it('lists sources of the unit and filters them by the row month', () => {
    const values = { type: 'country_india', unit: 'kwh' }
    expect(availableSources(config, values, 2025, ['type', 'unit']).map((o) => o.value)).toEqual([
      'cadi',
      'cea',
    ])
    expect(
      availableSources(config, { ...values, month: '6' }, 2025, ['type', 'unit']).map(
        (o) => o.value,
      ),
    ).toEqual(['cadi'])
    expect(
      availableSources(config, { ...values, month: 'Apr' }, 2025, ['type', 'unit']),
    ).toHaveLength(2)
  })

  it('falls back to EXIOBASE 3 for India when no source matches', () => {
    expect(
      availableSources(config, { country: 'india', unit: 'x' }, 2025, ['country', 'unit']),
    ).toEqual([{ value: 'exiobase_3', label: 'EXIOBASE 3' }])
  })

  it('walks a resolver tree by the dependency values', () => {
    const tree: FormConfig = {
      ...config,
      resolver: { getClasses: { Short_Haul: [{ value: 'economy', label: 'Economy' }] } },
    }
    const field: FormField = {
      id: 'class',
      type: 'select',
      options: { resolver: 'getClasses', dependsOn: ['type'] },
    }
    expect(fieldOptions(tree, field, { type: 'short_haul' }, 2025)).toEqual([
      { value: 'economy', label: 'Economy' },
    ])
    expect(fieldOptions(tree, field, { type: 'long_haul' }, 2025)).toEqual([])
    expect(fieldOptions(tree, field, {}, 2025)).toEqual([])
  })

  it('resolves a conditional dependsOn, falling back to the default case', () => {
    const dependsOn = {
      conditional: {
        field: 'type',
        cases: { vans: ['type', 'fuel_type', 'class'], default: ['type', 'class'] },
      },
    }
    expect(resolveDependsOn(dependsOn, { type: 'vans' })).toEqual(['type', 'fuel_type', 'class'])
    expect(resolveDependsOn(dependsOn, { type: 'rail' })).toEqual(['type', 'class'])
    expect(resolveDependsOn(dependsOn, {})).toEqual(['type', 'class'])
  })
})

describe('reset on change and auto-select', () => {
  it('clears the listed fields', () => {
    expect(resetsFor(config, 'type')).toEqual({ unit: null, source: null, consumption: null })
    expect(resetsFor(config, 'consumption')).toEqual({})
  })

  it('picks the only option of a visible select', () => {
    expect(autoSelections(config, { type: 'country_india' }, 2025)).toEqual({ unit: 'kwh' })
    expect(autoSelections(config, { type: 'COUNTRY_USA', unit: 'kwh' }, 2025)).toEqual({
      source: 'cadi',
    })
  })
})

describe('validate', () => {
  it('uses the required messages in field order', () => {
    expect(validate(config, {}, 2025)).toEqual({
      type: 'Please select a Name of Country',
      unit: 'Unit of Measurement is required',
      consumption: 'Consumption is required',
    })
  })

  it('accepts no minimum, checks numbers and max', () => {
    const withMax: FormConfig = {
      ...config,
      fields: [{ ...consumption, validation: { max: 10, required: true } }],
    }
    expect(validate(withMax, { consumption: -5 }, 2025)).toEqual({})
    expect(validate(withMax, { consumption: 'abc' }, 2025)).toEqual({
      consumption: 'Consumption must be a number',
    })
    expect(validate(withMax, { consumption: 11 }, 2025)).toEqual({
      consumption: 'Consumption must be at most 10',
    })
  })

  it('refuses a select value outside its options, by value or label', () => {
    const values = { type: 'India', unit: 'mwh', source: 'cadi', consumption: 1 }
    // The label passes; units of the context "India" are empty, so any unit passes too.
    expect(validate(config, values, 2025)).toEqual({})
    expect(validate(config, { ...values, type: 'country_india' }, 2025)).toEqual({
      unit: 'Unit of Measurement is invalid: "mwh"',
    })
  })

  it('skips hidden fields and, in bulk, fields hidden in Excel', () => {
    const remark: FormField = {
      id: 'origin_airport',
      type: 'airport_autocomplete',
      hideInExcel: true,
      validation: { required: { when: { resolver: 'isNewEntry' } } },
    }
    const withAirport = { ...config, fields: [remark] }
    expect(validate(withAirport, {}, 2025)).toEqual({
      origin_airport: 'origin_airport is required',
    })
    expect(validate(withAirport, {}, 2025, { bulk: true })).toEqual({})
    expect(
      isRequired(withAirport, remark, {}, 2025, { defaultValues: { id: 1, origin_airport: 'X' } }),
    ).toBe(false)
  })

  it('accepts month names against a month list', () => {
    const month: FormField = {
      id: 'month',
      type: 'select',
      label: 'Month',
      options: { static: [{ value: '3', label: 'Mar' }] },
    }
    expect(validate({ ...config, fields: [month] }, { month: 'march' }, 2025)).toEqual({})
    expect(validate({ ...config, fields: [month] }, { month: 'april' }, 2025)).toEqual({
      month: 'Month is invalid: "april"',
    })
  })
})

describe('selectText', () => {
  it('prefers the stored unit label, then the option label', () => {
    expect(
      selectText(config, unit, { type: 'country_india', unit: 'kwh', unitLabel: 'KWH' }, 2025),
    ).toBe('KWH')
    expect(selectText(config, type, { type: 'country_india' }, 2025)).toBe('India')
    expect(selectText(config, type, { type: 'gone' }, 2025)).toBe('gone')
    expect(selectText(config, type, {}, 2025)).toBe('-')
  })
})

import { describe, expect, it } from 'vitest'

import type { FormConfig } from './form-engine'
import { fieldChanges, snapshotRows } from './revisions'

const config: FormConfig = {
  fields: [
    {
      id: 'type',
      type: 'select',
      label: 'Fuel',
      options: { static: [{ value: 'gas', label: 'Natural gas', group: 'Gaseous' }] },
    },
    {
      id: 'unit',
      type: 'select',
      label: 'Unit',
      options: { static: [{ value: 'kwh', label: 'kWh' }] },
    },
    { id: 'consumption', type: 'number', label: 'Consumption' },
    { id: 'remark', type: 'text', label: 'Remarks', visibility: { showInEntryTable: false } },
    {
      id: 'source',
      type: 'select',
      label: 'Source',
      visibility: { conditions: [{ field: 'unit', operator: 'equals', value: 'mwh' }] },
    },
  ],
  emissionFactors: {},
}
const fmt = { number: (n: number) => n.toLocaleString('en-US', { maximumFractionDigits: 20 }) }

describe('fieldChanges', () => {
  it('lists changed answers with the unit, and the emission and factor rows', () => {
    const before = {
      type: 'gas',
      unit: 'kwh',
      unitLabel: 'kWh',
      consumption: 1000,
      emissions: 1.5,
      emissionFactor: '1.5',
    }
    const after = {
      ...before,
      consumption: 2000,
      remark: 'x',
      source: 'y',
      emissions: 3,
      emissionFactor: '1.5',
    }
    expect(fieldChanges(config, before, after, 2025, fmt)).toEqual([
      { label: 'Consumption', kind: 'modified', before: '1,000 kWh', after: '2,000 kWh' },
      { label: '', computed: 'emissions', kind: 'modified', before: '1.5', after: '3' },
    ])
  })

  it('marks added and removed answers and a changed factor', () => {
    const changes = fieldChanges(
      config,
      { type: null, consumption: 5, emissionFactor: 0 },
      { type: 'gas', consumption: null, emissionFactor: '2' },
      2025,
      fmt,
    )
    expect(changes).toEqual([
      { label: 'Fuel', kind: 'added', before: '-', after: 'Gaseous - Natural gas' },
      { label: 'Consumption', kind: 'removed', before: '5', after: '-' },
      { label: '', computed: 'factor', kind: 'added', before: '-', after: '2' },
    ])
  })
})

describe('snapshotRows', () => {
  it('lists the shown answers, then emission, factor and source', () => {
    const rows = snapshotRows(
      config,
      {
        type: 'gas',
        unit: 'kwh',
        consumption: 10,
        emissions: 0.02,
        emissionFactor: '2',
        emissionSource: 'defra',
      },
      2025,
      fmt,
    )
    expect(rows.map((r) => r.value)).toEqual([
      'Gaseous - Natural gas',
      'kWh',
      '10 kwh',
      '0.02',
      '2',
      'defra',
    ])
  })
})

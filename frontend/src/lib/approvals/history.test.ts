import type { FormConfig } from '@/lib/ghg/form-engine'

import { EMPTY, hiddenColumns, historyColumns, historyFields, historyNumber } from './history'

const number = (n: number) => `n${n}`

const config: FormConfig = {
  emissionFactors: {},
  fields: [
    {
      id: 'fuel',
      type: 'select',
      label: 'Type',
      options: { static: [{ value: 'diesel', label: 'Diesel', group: 'Liquid fuels' }] },
    },
    { id: 'consumption', type: 'number', label: 'Consumption' },
    { id: 'note_hidden', type: 'text', label: 'Hidden', visibility: { showInEntryTable: false } },
    { id: 'remarks', type: 'textarea', label: 'Remarks' },
    { id: 'supporting_document', type: 'file', label: 'File' },
  ],
}

describe('historyFields', () => {
  it('lists the table fields, then source, factor, emission, file and remarks', () => {
    const fields = historyFields(
      {
        questionCode: 'Q1',
        year: 2026,
        emission: '2.5',
        hasFile: true,
        info: {
          fuel: 'diesel',
          consumption: '1,000',
          emissionSourceLabel: 'DEFRA 2026',
          emissionFactor: 2.5,
          remarks: 'checked',
        },
      },
      config,
      number,
    )
    expect(fields.map((f) => [f.kind, f.label, f.value])).toEqual([
      ['field', 'Type', 'Liquid fuels - Diesel'],
      ['field', 'Consumption', 'n1000'],
      ['source', '', 'DEFRA 2026'],
      ['factor', '', 'n2.5'],
      ['emission', '', 'n2.5'],
      ['file', '', ''],
      ['remarks', '', 'checked'],
    ])
  })

  it('shows a dash for empty answers and no remark', () => {
    const fields = historyFields(
      { questionCode: 'Q1', year: 2026, emission: null, hasFile: false, info: {} },
      config,
      number,
    )
    expect(fields.find((f) => f.key === 'field:fuel')?.value).toBe(EMPTY)
    expect(fields.find((f) => f.kind === 'emission')?.value).toBe(EMPTY)
    expect(fields.find((f) => f.kind === 'file')?.value).toBe(EMPTY)
    expect(fields.find((f) => f.kind === 'remarks')?.value).toBe(EMPTY)
  })

  it('leaves out a category source and factor it has none of', () => {
    const fields = historyFields(
      { questionCode: 'C1', year: 2026, emission: '1', hasFile: false, info: { methodology: 'x' } },
      { emissionFactors: {}, fields: [] },
      number,
    )
    expect(fields.map((f) => f.kind)).toEqual(['emission', 'remarks'])
  })

  it('falls back to the stored answers without a form', () => {
    const fields = historyFields(
      {
        questionCode: 'Q1',
        year: 2026,
        emission: '1',
        hasFile: false,
        info: { fuel_type: 'Diesel', emissionFactor: 3, unitLabel: 'litres' },
      },
      null,
      number,
    )
    expect(fields[0]).toMatchObject({ label: 'Fuel Type', value: 'Diesel' })
  })
})

describe('hiddenColumns', () => {
  it('ports the per-category rules', () => {
    expect([...hiddenColumns('C14', null)].sort()).toEqual(['factor', 'source'])
    expect([...hiddenColumns('C3', 'average_data_method')]).toEqual(['source'])
    expect([...hiddenColumns('C8', 'average_data_method')]).toEqual(['factor'])
    expect(hiddenColumns('Q1', null).size).toBe(0)
  })
})

describe('helpers', () => {
  it('parses numbers as parseFloat does, without thousands commas', () => {
    expect(historyNumber('1,234.5')).toBe(1234.5)
    expect(historyNumber('12abc')).toBe(12)
    expect(historyNumber('abc')).toBeNull()
  })

  it('collects columns in first-seen order', () => {
    const a = { key: 'a', kind: 'field' as const, label: 'A', value: '1' }
    const b = { key: 'b', kind: 'field' as const, label: 'B', value: '2' }
    expect(historyColumns([[a], [b, a]]).map((c) => c.key)).toEqual(['a', 'b'])
  })
})

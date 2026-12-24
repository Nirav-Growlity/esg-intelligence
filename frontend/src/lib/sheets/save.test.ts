import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '@/api/fetcher'
import { newRow } from '@/lib/ghg/bulk-rows'

import type { Word } from './rows'
import { amountTotals, batchesOf, sendBatch } from './save'
import { suggest } from './suggest'

const save = vi.hoisted(() => vi.fn())
vi.mock('@/api/generated/ghg/ghg', () => ({ ghgBulkCreateEntries: save }))

const row = (site: string, month = '4', over: object = {}) => ({
  ...newRow({ site, year: '2025', month, consumption: 5 }),
  ...over,
})
const refusal = (status: number, problem: object = {}) =>
  new ApiError({ type: 'about:blank', title: 'No', status, ...problem })

beforeEach(() => {
  save.mockReset()
})

describe('the batches of a sheet', () => {
  it('holds one site and at most 50 rows', () => {
    const rows = [...Array.from({ length: 51 }, () => row('pune')), row('delhi', '5')]
    expect(batchesOf(rows, 'Q1').map((b) => b.rows.length)).toEqual([50, 1, 1])
  })

  it('holds one month of a category, whose entries take the request’s', () => {
    const rows = [row('pune'), row('pune', '5'), row('pune')]
    expect(batchesOf(rows, 'Q1')).toHaveLength(1)
    expect(batchesOf(rows, 'C1').map((b) => b.rows.length)).toEqual([2, 1])
  })

  it('sends rows that got no answer again under the same name', () => {
    const lost = [row('pune', '4', { sentIn: 'one' }), row('pune', '4', { sentIn: 'one' })]
    const batches = batchesOf([...lost, row('pune')], 'Q1')
    expect(batches[0]).toEqual({ importId: 'one', rows: lost })
    expect(batches[1].importId).not.toBe('one')
  })
})

describe('sending a batch', () => {
  const batch = () => ({ importId: 'one', rows: [row('pune'), row('pune', '5')] })

  it('keeps each row’s month for a question', async () => {
    expect(await sendBatch(batch(), 'Q1')).toEqual({ kind: 'saved' })
    expect(save).toHaveBeenCalledWith(
      {
        siteId: 'pune',
        year: '2025',
        month: '4',
        questionCode: 'Q1',
        importId: 'one',
        once: true,
        rowIndices: [0, 1],
        entries: [
          { year: '2025', month: '4', consumption: 5 },
          { year: '2025', month: '5', consumption: 5 },
        ],
      },
      { dryRun: false },
    )
  })

  it('sends a category’s rows with their method and no period', async () => {
    await sendBatch({ importId: 'one', rows: [row('pune')] }, 'C1', 'spend_based_method')
    expect(save.mock.calls[0][0]).toMatchObject({
      month: '4',
      entries: [{ consumption: 5, methodology: 'spend_based_method' }],
    })
  })

  it('takes a batch that was saved before for saved', async () => {
    save.mockRejectedValue(refusal(409, { type: 'already_saved' }))
    expect(await sendBatch(batch(), 'Q1')).toEqual({ kind: 'saved' })
  })

  it('gives a refusal to the rows it names, or to all of them', async () => {
    const sent = batch()
    save.mockRejectedValueOnce(
      refusal(422, { errors: [{ field: 'entries.1', message: 'Unit is required' }] }),
    )
    expect(await sendBatch(sent, 'Q1')).toEqual({
      kind: 'refused',
      messages: new Map([[sent.rows[1].id, 'Unit is required']]),
    })
    save.mockRejectedValueOnce(refusal(403, { detail: 'Site is locked' }))
    expect(await sendBatch(sent, 'Q1')).toEqual({
      kind: 'refused',
      messages: new Map(sent.rows.map((r) => [r.id, 'Site is locked'])),
    })
  })

  it('knows when the rows may be saved though no answer came', async () => {
    for (const [error, unsure] of [
      [new TypeError('Failed to fetch'), true],
      [refusal(502), true],
      [refusal(401), false],
      [refusal(429), false],
    ] as const) {
      save.mockRejectedValueOnce(error)
      expect(await sendBatch(batch(), 'Q1')).toEqual({ kind: 'stopped', error, unsure })
    }
  })
})

it('adds up the amounts by unit', () => {
  const rows = [
    newRow({ consumption: 10.5, unit: 'kwh' }),
    newRow({ consumption: '1200 kWh', unit: 'kwh' }),
    newRow({ consumption: 4, unit: 'kg' }),
    newRow({ consumption: 2, unit: 'kwh' }),
  ]
  const fields = [
    { id: 'consumption', label: 'Consumption' },
    { id: 'cost', label: 'Cost' },
  ]
  expect(amountTotals(rows, fields, ({ values }) => String(values.unit))).toEqual([
    {
      label: 'Consumption',
      amounts: [
        { unit: 'kwh', total: 12.5 },
        { unit: 'kg', total: 4 },
      ],
    },
  ])
})

it('adds up distances by passengers, which are saved as travel', () => {
  const rows = [
    newRow({ consumption: 10, unit: 'km' }),
    newRow({ travel: 7, unit: 'passenger.km' }),
    newRow({ consumption: '', travel: 5, unit: 'passenger.km' }),
  ]
  const unitOf = ({ values }: { values: object }) => (values as { unit: string }).unit
  const distance = { id: 'consumption', label: 'Distance' }
  expect(amountTotals(rows, [distance], unitOf)).toEqual([
    {
      label: 'Distance',
      amounts: [
        { unit: 'km', total: 10 },
        { unit: 'passenger.km', total: 12 },
      ],
    },
  ])
  // Not twice where the form has a column of its own for it.
  const both = amountTotals(rows, [distance, { id: 'travel', label: 'Travel' }], unitOf)
  expect(both.map((sum) => sum.amounts.map((a) => a.total))).toEqual([[10], [12]])
})

describe('suggestions for words', () => {
  const word = (field: string, text: string, options: string[]): Word => ({
    key: `${field}:${text}`,
    field: { id: field, type: 'select', label: field },
    text,
    of: '',
    options: options.map((value) => ({ value, label: value.toUpperCase() })),
    value: null,
    rows: new Set([1]),
    years: new Set([2025]),
  })

  it('asks for the words that a settled word opens', async () => {
    const fuel = word('type', 'HSD', ['diesel', 'lpg'])
    const unit = word('unit', 'Ltr', ['litres', 'kwh'])
    const ask = vi
      .fn()
      .mockResolvedValueOnce({ matches: [[0]], error: '' })
      .mockResolvedValueOnce({ matches: [[null]], error: '' })
    const { choices, failed } = await suggest(
      (known) => (known.has(fuel.key) ? [{ ...fuel, value: 'diesel' }, unit] : [fuel]),
      new Map(),
      ask,
    )
    expect(ask.mock.calls.map(([sent]) => sent as unknown)).toEqual([
      { field: 'type', groups: [{ words: ['HSD'], options: ['DIESEL', 'LPG'] }] },
      { field: 'unit', groups: [{ words: ['Ltr'], options: ['LITRES', 'KWH'] }] },
    ])
    expect([...choices]).toEqual([
      [fuel.key, 'diesel'],
      [unit.key, null],
    ])
    expect(failed).toBe(false)
  })

  it('never sends a site’s name, nor an answer the sheet leaves out', async () => {
    const ask = vi.fn()
    await suggest(() => [word('site', 'Pune', ['p1']), word('type', '', ['lpg'])], new Map(), ask)
    expect(ask).not.toHaveBeenCalled()
  })

  it('keeps what it found when an answer does not come', async () => {
    const fuel = word('type', 'HSD', ['diesel'])
    const before = new Map([['x', 'y']])
    for (const ask of [
      vi.fn().mockRejectedValue(new Error('offline')),
      vi.fn().mockResolvedValue({ matches: [], error: 'unavailable' }),
    ]) {
      expect(await suggest(() => [fuel], before, ask)).toEqual({ choices: before, failed: true })
    }
  })
})

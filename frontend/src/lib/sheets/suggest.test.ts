import { describe, expect, it, vi } from 'vitest'

import { LEAVE_OUT, type Word } from './rows'
import { suggest } from './suggest'

const word = (field: string, text: string, options: string[], over: Partial<Word> = {}): Word => ({
  key: `${field}:${text}`,
  field: { id: field, type: 'select', label: field },
  text,
  of: '',
  options: options.map((value) => ({ value, label: value.toUpperCase() })),
  value: null,
  sure: false,
  rows: new Set([1]),
  years: new Set([2025]),
  ...over,
})
const sure = (option: number) => ({ option, sure: true, leaveOut: false })
const none = { option: null, sure: false, leaveOut: false }

describe('suggestions for words', () => {
  it('asks for the words that a settled word opens', async () => {
    const fuel = word('type', 'HSD', ['diesel', 'lpg'])
    const unit = word('unit', 'drums', ['litres', 'kwh'])
    const ask = vi
      .fn()
      .mockResolvedValueOnce({ matches: [[sure(0)]], error: '' })
      .mockResolvedValueOnce({ matches: [[none]], error: '' })
    const { choices, failed } = await suggest(
      (known) => (known.has(fuel.key) ? [{ ...fuel, value: 'diesel' }, unit] : [fuel]),
      new Map(),
      ask,
      'Fuel register',
    )
    expect(ask.mock.calls.map(([sent]) => sent as unknown)).toEqual([
      {
        field: 'type',
        about: 'Fuel register',
        groups: [{ words: ['HSD'], options: ['DIESEL', 'LPG'] }],
      },
      {
        field: 'unit',
        about: 'Fuel register',
        groups: [{ words: ['drums'], options: ['LITRES', 'KWH'] }],
      },
    ])
    expect([...choices]).toEqual([
      [fuel.key, { value: 'diesel', sure: true }],
      [unit.key, { value: null, sure: false }],
    ])
    expect(failed).toBe(false)
  })

  it('asks what a blank cell would be, by the answers before it', async () => {
    const vehicle = word('type', '', ['car', 'bus'])
    const fuel = word('fuel', '', ['petrol', 'diesel'], { of: 'Car, Small' })
    const ask = vi.fn().mockResolvedValue({ matches: [[{ ...none, option: 1 }]], error: '' })
    const { choices } = await suggest(() => [vehicle, fuel], new Map(), ask, 'x'.repeat(400))
    expect(ask.mock.calls.map(([sent]) => (sent as { groups: unknown }).groups)).toEqual([
      [{ words: ['(not stated)'], options: ['CAR', 'BUS'] }],
      [{ words: ['(not stated), Car, Small'], options: ['PETROL', 'DIESEL'] }],
    ])
    expect((ask.mock.calls[0][0] as { about: string }).about).toHaveLength(300)
    expect([...choices.values()]).toEqual([
      { value: 'bus', sure: false },
      { value: 'diesel', sure: false },
    ])
  })

  it('keeps that the rows of a word should make no entry', async () => {
    const walk = word('type', 'Walking', ['car'])
    const ask = vi
      .fn()
      .mockResolvedValue({ matches: [[{ option: null, sure: true, leaveOut: true }]], error: '' })
    const { choices } = await suggest(() => [walk], new Map(), ask, '')
    expect(choices.get(walk.key)).toEqual({ value: LEAVE_OUT, sure: true })
  })

  it('never sends a site’s name, a unit the sheet does not give, nor a word with an answer', async () => {
    const ask = vi.fn()
    const settled = word('type', 'LPG gas', ['lpg'], { value: 'lpg' })
    await suggest(
      () => [word('site', 'Pune', ['p1']), word('unit', '', ['kg', 'litres']), settled],
      new Map(),
      ask,
      '',
    )
    expect(ask).not.toHaveBeenCalled()
  })

  it('keeps what it found when an answer does not come', async () => {
    const fuel = word('type', 'HSD', ['diesel'])
    const before = new Map([['x', { value: 'y', sure: true }]])
    for (const ask of [
      vi.fn().mockRejectedValue(new Error('offline')),
      vi.fn().mockResolvedValue({ matches: [], error: 'unavailable' }),
    ]) {
      expect(await suggest(() => [fuel], before, ask, '')).toEqual({
        choices: before,
        failed: true,
      })
    }
  })
})

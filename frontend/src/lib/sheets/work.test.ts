import { describe, expect, it, vi } from 'vitest'

import { ApiError } from '@/api/fetcher'
import type { SheetColumnsIn, SheetSample } from '@/api/generated/model'
import type { FormConfig } from '@/lib/ghg/form-engine'

import type { Sheet } from './file'
import { LEAVE_OUT } from './rows'
import type { Batch, Outcome } from './save'
import { createWork, type Work, type WorkDeps } from './work'

const SITES = [
  { id: 'pune', name: 'Pune Plant', country: 'India' },
  { id: 'delhi', name: 'Delhi Office', country: 'India' },
]

const FUELS = [
  { value: 'blend', label: 'Diesel (average biofuel blend)' },
  { value: 'mineral', label: 'Diesel (100% mineral diesel)' },
  { value: 'lpg', label: 'LPG' },
]
const units = { litres: { label: 'litres' }, tonnes: { label: 'tonnes' } }

/** A form of fuels, whose list and units can differ by year. */
const formOf = (fuels = FUELS, listed: object = units): FormConfig =>
  ({
    fields: [
      {
        id: 'type',
        type: 'select',
        label: 'Fuel',
        options: { static: fuels },
        validation: { required: true },
      },
      {
        id: 'unit',
        type: 'select',
        label: 'Unit',
        options: { resolver: 'getAvailableUnits', dependsOn: ['type'] },
        validation: { required: true },
      },
      { id: 'consumption', type: 'number', label: 'Consumption', validation: { required: true } },
      { id: 'remark', type: 'text', label: 'Remark' },
    ],
    emissionFactors: Object.fromEntries(
      fuels.map(({ value }) => [value, { 2024: listed, 2025: listed, 2026: listed }]),
    ),
  }) as unknown as FormConfig

const sheetOf = (name: string, text: string): Sheet => {
  const lines = text.trim().split('\n')
  return {
    name,
    width: lines[0].split(',').length,
    mark: '.',
    rows: lines.map((line, n) => ({
      number: n + 1,
      cells: line.split(',').map((part) => {
        const shown = part.trim()
        return { text: shown, value: /^\d+(\.\d+)?$/.test(shown) ? Number(shown) : shown || null }
      }),
    })),
  }
}

const HEADINGS: Record<string, string> = {
  Plant: '@site',
  Date: '@date',
  Month: '@month',
  Year: '@year',
  Fuel: 'type',
  Unit: 'unit',
  Qty: 'consumption',
}

/** What Claude makes of the words of these tests. */
const KNOWN: Record<string, { is?: RegExp; sure?: boolean; leaveOut?: boolean }> = {
  HSD: { is: /^Diesel \(average/, sure: true },
  Diesel: { is: /^Diesel \(average/ },
  Gas: { is: /^LPG/ },
  Walking: { leaveOut: true },
}

const REGISTER = `Plant,Fuel,Unit,Qty,Date
Pune Plant,LPG,litres,5,15/04/2025
Pune Plant,LPG,litres,6,16/04/2025
Delhi Office,LPG,litres,7,17/05/2025`

type Asked<T> = (data: T) => unknown

type Fakes = Omit<Required<WorkDeps>, 'sites' | 'year' | 'labels' | 'open'>

function start(books: Record<string, Sheet[]>, over: Partial<Fakes> = {}) {
  const deps: Fakes = {
    question: vi.fn<Fakes['question']>(({ rows }) =>
      Promise.resolve({
        kind: 'entries',
        reads: [
          {
            questionCode: 'Q1',
            methodology: '',
            name: '',
            columns: [rows[0].indexOf('Qty')],
            rows: [],
          },
        ],
        error: '',
      }),
    ),
    columns: vi.fn<Fakes['columns']>(({ sample }) =>
      Promise.resolve({
        headerRow: 0,
        columns: sample.rows[0].map((heading) => HEADINGS[heading] ?? ''),
        monthAmountsFill: '',
        printed: {},
        error: '',
      }),
    ),
    words: vi.fn<Fakes['words']>(({ groups }) =>
      Promise.resolve({
        matches: groups.map((group) =>
          group.words.map((word) => {
            const known = word in KNOWN ? KNOWN[word] : {}
            const at = group.options.findIndex((option) => known.is?.test(option))
            return {
              option: at < 0 ? null : at,
              sure: known.sure ?? false,
              leaveOut: known.leaveOut ?? false,
            }
          }),
        ),
        error: '',
      }),
    ),
    form: vi.fn<Fakes['form']>(() => Promise.resolve(formOf())),
    methods: vi.fn<Fakes['methods']>(() => Promise.resolve([])),
    filled: vi.fn<Fakes['filled']>(() => Promise.resolve([])),
    distance: vi.fn<Fakes['distance']>(() => Promise.resolve(1148.4)),
    remembered: vi.fn<Fakes['remembered']>(() => Promise.resolve([])),
    remember: vi.fn<Fakes['remember']>(() => Promise.resolve({})),
    send: vi.fn<Fakes['send']>(() => Promise.resolve({ kind: 'saved' })),
    ...over,
  }
  const work = createWork({
    sites: SITES,
    year: 2025,
    labels: {
      site: 'Site',
      year: 'Year',
      month: 'Month',
      remark: ({ file, sheet, rows }) => `${file}, ${sheet}, ${rows} rows`,
    },
    open: (file) => Promise.resolve(books[file.name]),
    ...deps,
  })
  work.addFiles(
    Object.keys(books).map((name) => ({ id: name, file: new File(['x'], name), siteId: '' })),
  )
  return { work, deps }
}

// A busy machine takes its time.
vi.setConfig({ testTimeout: 30_000 })

const state = (work: Work) => work.store.getState()
const read = (work: Work) =>
  vi.waitFor(() => {
    expect(state(work).reading).toBeNull()
    expect(state(work).checking).toBe(false)
  }, 10_000)
/** Waits until what an answer touched is made anew. */
const settled = async (work: Work) => {
  for (let n = 0; n < 5; n++) await new Promise((go) => setTimeout(go))
  await read(work)
}
const ask = (work: Work, text: string) => {
  const found = [...state(work).questions, ...state(work).matched].find((q) => q.text === text)
  if (!found) throw new Error(`No question about ${text}`)
  return found
}
const sentValues = (send: Fakes['send']) =>
  vi.mocked(send).mock.calls.flatMap(([batch]) => batch.rows.map((row) => row.values))

const byRows = (...reads: [string, number[]][]) =>
  vi.fn<Fakes['question']>(() =>
    Promise.resolve({
      kind: 'entries',
      reads: reads.map(([questionCode, rows]) => ({
        questionCode,
        methodology: '',
        name: '',
        columns: [2],
        rows,
      })),
      error: '',
    }),
  )
const byColumn = (...columns: number[]) =>
  vi.fn<Fakes['question']>(() =>
    Promise.resolve({
      kind: 'entries',
      reads: [{ questionCode: 'Q1', methodology: '', name: '', columns, rows: [] }],
      error: '',
    }),
  )
const underTitle = vi.fn<Fakes['columns']>(({ sample }) =>
  Promise.resolve({
    headerRow: 1,
    columns: sample.rows[1].map((heading) => HEADINGS[heading] ?? ''),
    monthAmountsFill: '',
    printed: {},
    error: '',
  }),
)

describe('reading the files', () => {
  it('reads every sheet of every file, at most four requests at a time', async () => {
    let running = 0
    let most = 0
    const slowly =
      <T>(task: Asked<T>) =>
      async (data: T) => {
        most = Math.max(most, ++running)
        await new Promise((go) => setTimeout(go, 1))
        running--
        return task(data)
      }
    const sheets = (count: number) =>
      Array.from({ length: count }, (_, n) =>
        sheetOf(`S${n}`, `Plant,Fuel,Unit,Qty,Date\nPune Plant,LPG,litres,${n + 1},15/04/2025`),
      )
    const plain = start({})
    const { work } = start(
      { 'A.xlsx': sheets(5), 'B.xlsx': sheets(3) },
      {
        question: slowly(plain.deps.question) as WorkDeps['question'],
        columns: slowly(plain.deps.columns) as WorkDeps['columns'],
      },
    )
    expect(state(work).reading).not.toBeNull()
    await read(work)
    expect(state(work).groups).toHaveLength(8)
    expect(most).toBe(4)
  })

  it('asks for the entry type, the columns, the form and then the words', async () => {
    const order: string[] = []
    const { deps } = start({})
    const noted =
      <T>(name: string, task: Asked<T>) =>
      (data: T) => {
        order.push(name)
        return task(data)
      }
    const { work } = start(
      {
        'Fuel.xlsx': [
          sheetOf('April', 'Plant,Fuel,Unit,Qty,Date\nPune Plant,HSD,litres,5,15/04/2025'),
        ],
      },
      {
        question: noted('question', deps.question) as WorkDeps['question'],
        columns: noted('columns', deps.columns) as WorkDeps['columns'],
        words: noted('words', deps.words) as WorkDeps['words'],
      },
    )
    await read(work)
    expect(order).toEqual(['question', 'columns', 'words'])
    expect(state(work).matched).toMatchObject([{ text: 'HSD', value: 'blend' }])
    expect(state(work).questions).toEqual([])
    expect(state(work).ready).toBe(1)
  })

  it('adds up rows of one month, site and answer, and says where they come from', async () => {
    const { work, deps } = start({ 'Fuel.xlsx': [sheetOf('Register', REGISTER)] })
    await read(work)
    expect(state(work).groups).toMatchObject([
      {
        code: 'Q1',
        ticked: true,
        rows: 3,
        entries: 2,
        totals: [{ unit: 'litres', total: 18 }],
      },
    ])
    await work.add()
    expect(sentValues(deps.send)).toMatchObject([
      { site: 'pune', month: '4', consumption: 11, remark: 'Fuel.xlsx, Register, 2 rows' },
      { site: 'delhi', month: '5', consumption: 7, remark: 'Fuel.xlsx, Register, 1 rows' },
    ])
    expect(state(work).phase).toBe('done')
  })

  it('gives rows with a route, but no date, the year and month of a yearly list', async () => {
    const { work, deps } = start(
      {
        'Trucks 2025.xlsx': [
          sheetOf('Trucks', 'Plant,Fuel,Unit,Qty,From,To\nPune Plant,LPG,litres,5,Pune,Delhi'),
        ],
      },
      {
        columns: vi.fn<Fakes['columns']>(() =>
          Promise.resolve({
            headerRow: 0,
            columns: ['@site', 'type', 'unit', 'consumption', '@from', '@to'],
            monthAmountsFill: '',
            printed: {},
            error: '',
          }),
        ),
      },
    )
    await read(work)
    expect(state(work).groups).toMatchObject([{ entries: 1, issues: 0 }])
    await work.add()
    expect(sentValues(deps.send)).toMatchObject([{ year: '2025', month: '4', consumption: 5 }])
  })

  /** Rows of two entry types and of their emissions, as a yearly energy list has them. */
  const energy = (more = '') => `Company energy,,,
Fuel,Unit,Qty,Year
LPG,litres,5,2025
,t CO2e,1,2025
Gas,tonnes,7,2025
LPG,litres,6,2025${more}`
  it('gives each entry type its own rows of one column', async () => {
    const { work } = start(
      { 'Energy.xlsx': [sheetOf('Mix', energy())] },
      { question: byRows(['Q1', [2, 5]], ['Q2', [4]]), columns: underTitle },
    )
    await read(work)
    expect(
      vi.mocked(underTitle).mock.calls.map(([{ sample }]) => sample.rows.map((row) => row[2])),
    ).toEqual([
      ['', 'Qty', '5', '6'],
      ['', 'Qty', '7'],
    ])
    expect(state(work).groups).toMatchObject([
      { code: 'Q1', rows: 2, totals: [{ unit: 'litres', total: 11 }] },
      { code: 'Q2', rows: 1, totals: [{ unit: 'tonnes', total: 7 }] },
    ])
    expect(state(work).outRows).toMatchObject([{ rows: { other: [4] } }])
  })

  it('makes no entry of emission results, and lets no row name the others', async () => {
    const question = vi.fn<Fakes['question']>(() =>
      Promise.resolve({
        kind: 'entries',
        reads: [{ questionCode: 'Q1', methodology: '', name: 'LPG', columns: [2], rows: [] }],
        error: '',
      }),
    )
    const { work } = start(
      { 'Energy.xlsx': [sheetOf('Mix', energy())] },
      { question, columns: underTitle },
    )
    await read(work)
    expect(state(work).groups).toMatchObject([{ name: '', entries: 2 }])
    expect(state(work).outRows).toMatchObject([{ rows: { skipped: [4] } }])
    expect(ask(work, 't CO2e')).toMatchObject({ value: LEAVE_OUT, sure: true })
  })

  it('leaves out a longer sheet of several entry types, whose rows nobody told apart', async () => {
    const book = { 'Energy.xlsx': [sheetOf('Mix', energy('\nLPG,litres,1,2025'.repeat(20)))] }
    const mixed = start(book, {
      question: byRows(['Q1', [2, 5]], ['Q2', [4]]),
      columns: underTitle,
    })
    await read(mixed.work)
    expect(state(mixed.work)).toMatchObject({ groups: [], outSheets: [{ why: { why: 'mixed' } }] })
    const alike = start(book, {
      question: byRows(['Q1', [2, 5]], ['Q1', [4]]),
      columns: underTitle,
    })
    await read(alike.work)
    // All but the emissions.
    expect(state(alike.work).groups).toMatchObject([{ code: 'Q1', rows: 23 }])
  })

  it('gives no read a row above its own that none of them claims', async () => {
    const { work } = start(
      {
        'Energy.xlsx': [
          sheetOf(
            'Mix',
            `Company energy,,,
Fuel,Unit,Qty,Year
Solar,kWh,5000,2025
LPG,litres,5,2025
LPG,litres,,2025
Gas,tonnes,7,2025`,
          ),
        ],
      },
      { question: byRows(['Q1', [3, 4]], ['Q2', [5]]), columns: underTitle },
    )
    await read(work)
    expect(state(work).groups).toMatchObject([
      { code: 'Q1', rows: 1, totals: [{ unit: 'litres', total: 5 }] },
      { code: 'Q2', rows: 1, totals: [{ unit: 'tonnes', total: 7 }] },
    ])
    expect(state(work).outRows).toMatchObject([{ rows: { other: [3], empty: [5] } }])
  })

  it('uses the amounts it was read for, though their column was passed over', async () => {
    const { deps } = start({})
    const columns = vi.fn<Fakes['columns']>(async (data) => {
      const found = await deps.columns(data)
      return { ...found, columns: found.columns.map((use) => (use === 'consumption' ? '' : use)) }
    })
    const { work } = start({ 'Fuel.xlsx': [sheetOf('Register', REGISTER)] }, { columns })
    await read(work)
    expect(state(work).groups).toMatchObject([{ rows: 3, totals: [{ total: 18 }] }])
  })

  it('leaves out what holds no entries, and reads it when asked to', async () => {
    const { deps } = start({})
    const question = vi.fn(({ sheetName, ...sample }: SheetSample) =>
      sheetName === 'Summary'
        ? Promise.resolve({ kind: 'totals' as const, reads: [], error: '' as const })
        : deps.question({ sheetName, ...sample }),
    )
    const { work } = start(
      { 'Fuel.xlsx': [sheetOf('Register', REGISTER), sheetOf('Summary', REGISTER)] },
      { question },
    )
    await read(work)
    expect(state(work).groups).toHaveLength(1)
    const [left] = state(work).outSheets
    expect(left).toMatchObject({ sheet: 'Summary', why: { why: 'totals' } })

    const id = work.readAnyway(left.tableId)
    expect(state(work).outSheets).toMatchObject([{ why: { why: 'question' } }])
    work.setQuestion(id ?? '', 'Q1')
    await settled(work)
    expect(state(work).groups).toHaveLength(2)
    // The same amounts are there already.
    expect(state(work).groups[1]).toMatchObject({ ticked: false })
  })

  it('lists a sheet that could not be read, and reads it again', async () => {
    const { deps } = start({})
    const question = vi.fn(deps.question).mockRejectedValueOnce(new Error('offline'))
    const { work } = start({ 'Fuel.xlsx': [sheetOf('Register', REGISTER)] }, { question })
    await read(work)
    expect(state(work).outSheets).toMatchObject([{ why: { why: 'failed' } }])
    work.retry(state(work).outSheets[0].tableId)
    await settled(work)
    expect(state(work).outSheets).toEqual([])
    expect(state(work).ready).toBe(2)
  })

  it('drops the late answer of a try that was given up', async () => {
    const { deps } = start({})
    let late: () => void = () => undefined
    const columns = vi.fn(deps.columns).mockImplementationOnce(
      (data) =>
        new Promise((go) => {
          late = () => {
            void deps.columns(data).then((found) => {
              go({ ...found, columns: found.columns.map(() => '') })
            })
          }
        }),
    )
    const { work } = start({ 'Fuel.xlsx': [sheetOf('Register', REGISTER)] }, { columns })
    await vi.waitFor(() => expect(columns).toHaveBeenCalledTimes(1))
    const [id] = [...state(work).details.keys()]
    work.setQuestion(id, 'Q2')
    await settled(work)
    expect(state(work).groups).toMatchObject([{ code: 'Q2', entries: 2 }])
    late()
    await settled(work)
    expect(state(work).groups).toMatchObject([{ code: 'Q2', entries: 2 }])
  })
})

describe('the answers', () => {
  it('lists open ones first, then guesses, and keeps an answered one in its place', async () => {
    const { work, deps } = start({
      'Fuel.xlsx': [
        sheetOf(
          'April',
          `Plant,Fuel,Unit,Qty,Date
Pune Plant,Diesel,litres,5,15/04/2025
Pune Plant,Diesel,litres,6,15/05/2025
RND,HSD,litres,7,15/04/2025`,
        ),
      ],
    })
    await read(work)
    expect(state(work).questions.map((q) => [q.text, q.value])).toEqual([
      ['RND', null],
      ['Diesel', 'blend'],
    ])
    expect(state(work).matched.map((q) => q.text)).toEqual(['HSD'])
    expect(state(work).open).toHaveLength(1)
    // The organization's own names stay here.
    for (const [data] of vi.mocked(deps.words).mock.calls)
      expect(JSON.stringify(data)).not.toMatch(/RND.*Pune/)

    expect(await work.add()).toEqual({ added: 0, refused: 0 })
    expect(deps.send).not.toHaveBeenCalled()

    work.answer(ask(work, 'RND').key, 'delhi')
    await settled(work)
    expect(state(work).questions.map((q) => [q.text, q.value])).toEqual([
      ['RND', 'delhi'],
      ['Diesel', 'blend'],
    ])
    expect(state(work).open).toEqual([])
    expect(state(work).ready).toBe(3)
  })

  it('asks about a word once for all files', async () => {
    const text = 'Plant,Fuel,Unit,Qty,Date\nPune Plant,Diesel,litres,'
    const { work, deps } = start({
      'A.xlsx': [sheetOf('One', `${text}5,15/04/2025`)],
      'B.xlsx': [sheetOf('Two', `${text}9,15/05/2025`)],
    })
    await read(work)
    expect(state(work).questions).toMatchObject([{ text: 'Diesel', rows: 2 }])
    expect(deps.words).toHaveBeenCalledTimes(1)
    work.answer(ask(work, 'Diesel').key, 'mineral')
    await settled(work)
    await work.add()
    expect(sentValues(deps.send).map((v) => v.type)).toEqual(['mineral', 'mineral'])
  })

  it('uses what was answered before and asks nobody', async () => {
    const { work, deps } = start(
      {
        'Fuel.xlsx': [sheetOf('April', 'Plant,Fuel,Unit,Qty,Date\nRND,Diesel,litres,5,15/04/2025')],
      },
      {
        remembered: () =>
          Promise.resolve([
            { question: '', field: 'site', text: 'rnd', value: 'delhi' },
            { question: 'Q1', field: 'type', text: 'diesel', value: 'mineral' },
          ]),
      },
    )
    await read(work)
    expect(deps.words).not.toHaveBeenCalled()
    expect(state(work).questions).toEqual([])
    expect(state(work).matched).toHaveLength(2)
    await work.add()
    expect(sentValues(deps.send)).toMatchObject([{ site: 'delhi', type: 'mineral' }])
    // Nothing new to remember.
    expect(deps.remember).not.toHaveBeenCalled()
  })

  it('takes no answer from before whose option is gone', async () => {
    const { work } = start(
      {
        'Fuel.xlsx': [
          sheetOf('April', 'Plant,Fuel,Unit,Qty,Date\nPune Plant,Diesel,litres,5,15/04/2025'),
        ],
      },
      {
        remembered: () =>
          Promise.resolve([{ question: 'Q1', field: 'type', text: 'diesel', value: 'gone' }]),
      },
    )
    await read(work)
    expect(ask(work, 'Diesel')).toMatchObject({ value: 'blend', sure: false })
  })

  const TWO_YEARS = `Plant,Fuel,Unit,Qty,Date
Pune Plant,Gas,litres,5,15/04/2025
Pune Plant,Gas,litres,6,15/05/2025
Pune Plant,Gas,litres,7,15/01/2026`

  it('asks once for a word whose list differs by year, and applies the answer by name', async () => {
    const form = (_code: string, year: number) =>
      Promise.resolve(
        formOf(
          year === 2026
            ? [
                { value: 'new_lpg', label: 'LPG' },
                { value: 'new_d', label: 'Diesel (100% mineral diesel)' },
              ]
            : FUELS,
        ),
      )
    const { work, deps } = start({ 'Fuel.xlsx': [sheetOf('Register', TWO_YEARS)] }, { form })
    await read(work)
    expect(state(work).questions).toMatchObject([{ text: 'Gas', value: 'lpg', rows: 3 }])
    work.answer(ask(work, 'Gas').key, 'mineral')
    await settled(work)
    expect(state(work).questions).toHaveLength(1)
    await work.add()
    expect(sentValues(deps.send).map((v) => v.type)).toEqual(['mineral', 'mineral', 'new_d'])
  })

  it('leaves the year open whose list has no such option', async () => {
    const form = (_code: string, year: number) =>
      Promise.resolve(formOf(year === 2026 ? [{ value: 'new_lpg', label: 'LPG' }] : FUELS))
    const { work } = start({ 'Fuel.xlsx': [sheetOf('Register', TWO_YEARS)] }, { form })
    await read(work)
    work.answer(ask(work, 'Gas').key, 'mineral')
    await settled(work)
    // Claude's own guess still holds where the person's answer can't.
    const [first, second] = state(work).questions
    expect(first).toMatchObject({ value: 'mineral', rows: 2 })
    expect(second).toMatchObject({ years: '2026', value: 'new_lpg', rows: 1 })
  })

  it('makes no entry of what is left out, and says so', async () => {
    const { work } = start({
      'Fuel.xlsx': [
        sheetOf(
          'April',
          `Plant,Fuel,Unit,Qty,Date
Pune Plant,Walking,litres,5,15/04/2025
Pune Plant,LPG,litres,6,15/04/2025`,
        ),
      ],
    })
    await read(work)
    expect(ask(work, 'Walking').value).toBe(LEAVE_OUT)
    expect(state(work).groups).toMatchObject([{ entries: 1, totals: [{ total: 6 }] }])
    expect(state(work).outRows).toMatchObject([{ rows: { skipped: [2] } }])
  })

  it('puts a yearly total in April, which the person can change', async () => {
    const { work, deps } = start({
      'Fuel.xlsx': [sheetOf('Totals', 'Plant,Fuel,Unit,Qty,Year\nPune Plant,LPG,litres,5,2025')],
    })
    await read(work)
    const [month] = state(work).questions
    expect(month).toMatchObject({ kind: 'month', value: '4' })
    expect(state(work).open).toEqual([])
    work.answer(month.key, '6')
    await settled(work)
    await work.add()
    expect(sentValues(deps.send)).toMatchObject([{ year: '2025', month: '6' }])
  })

  it('takes the month from the name of the sheet', async () => {
    const { work } = start({
      'Fuel.xlsx': [sheetOf('June', 'Plant,Fuel,Unit,Qty,Year\nPune Plant,LPG,litres,5,2025')],
    })
    await read(work)
    expect(state(work).questions).toEqual([])
    expect(state(work).matched).toMatchObject([{ kind: 'month', value: '6' }])
  })

  it('asks for the year and the site of a file that names neither', async () => {
    const { work, deps } = start({
      'Fuel.xlsx': [sheetOf('Sheet1', 'Fuel,Unit,Qty,Month\nLPG,litres,5,April')],
    })
    await read(work)
    const open = state(work).questions.filter((q) => q.value === null)
    expect(open.map((q) => q.kind).sort()).toEqual(['site', 'year'])
    for (const { key, kind } of open) work.answer(key, kind === 'site' ? 'pune' : '2024-25')
    await settled(work)
    expect(state(work).open).toEqual([])
    await work.add()
    expect(sentValues(deps.send)).toMatchObject([{ site: 'pune', year: '2024', month: '4' }])
  })

  it('takes the year of the file’s name for one that the titles contradict, to be checked', async () => {
    const text = 'Factors of 2022,,,\nFuel,Unit,Qty,Month\nLPG,litres,5,April'
    const { work } = start(
      { 'Fuel FY 2023-24.xlsx': [sheetOf('Sheet1', text)] },
      { question: byRows(['Q1', []]), columns: underTitle },
    )
    await read(work)
    const year = state(work).questions.find((q) => q.kind === 'year')
    expect(year).toMatchObject({ value: '2023-24', isPersons: false })
  })

  it('asks for one site when a column names many that are none', async () => {
    const rows = ['Ace', 'Bolt', 'Cord', 'Dune', 'Echo', 'Fern'].map(
      (name) => `${name},LPG,litres,5,15/04/2025`,
    )
    const { work } = start({
      'Fuel.xlsx': [sheetOf('Sheet1', ['Plant,Fuel,Unit,Qty,Date', ...rows].join('\n'))],
    })
    await read(work)
    expect(state(work).questions).toMatchObject([{ kind: 'site', value: null }])
  })

  it('adds nothing that an answer just changed before it is made anew', async () => {
    const { work, deps } = start({
      'Fuel.xlsx': [
        sheetOf('April', 'Plant,Fuel,Unit,Qty,Date\nPune Plant,Diesel,litres,5,15/04/2025'),
      ],
    })
    await read(work)
    work.answer(ask(work, 'Diesel').key, 'mineral')
    await work.add()
    expect(sentValues(deps.send)).toMatchObject([{ type: 'mineral' }])
  })
})

describe('what a file leaves open', () => {
  const freight = {
    fields: [
      {
        id: 'type',
        type: 'select',
        label: 'Vehicle',
        options: { static: FUELS },
        validation: { required: true },
      },
      {
        id: 'unit',
        type: 'select',
        label: 'Unit',
        options: { static: [{ value: 'tonne.km', label: 'tonne.km' }] },
        validation: { required: true },
      },
      { id: 'no_of_tonne', type: 'number', label: 'Tonnes', validation: { required: true } },
      { id: 'travel', type: 'number', label: 'Distance (km)', validation: { required: true } },
    ],
    emissionFactors: {},
  } as unknown as FormConfig
  const trucks = (heading: string, unitsBeside: string[] = []) => {
    const rows = (unitsBeside.length ? unitsBeside : ['']).map(
      (unit, n) => `Pune Plant,LPG,12500,${unit},${1400 + n},15/04/2025`,
    )
    return start(
      {
        'Trucks.xlsx': [
          sheetOf(
            'M G Road',
            [`Plant,Vehicle,${heading},UoM,Distance (km),Date`, ...rows].join('\n'),
          ),
        ],
      },
      {
        form: vi.fn<Fakes['form']>(() => Promise.resolve(freight)),
        columns: vi.fn<Fakes['columns']>(() =>
          Promise.resolve({
            headerRow: 0,
            columns: [
              '@site',
              'type',
              'no_of_tonne',
              unitsBeside.length ? 'unit' : '',
              'travel',
              '@date',
            ],
            monthAmountsFill: '',
            printed: {},
            error: '',
          }),
        ),
      },
    )
  }

  it('asks for the unit of a weight that names none', async () => {
    const { work, deps } = trucks('Weight')
    await read(work)
    expect(state(work).open).toHaveLength(1)
    expect(ask(work, 'Weight')).toMatchObject({ kind: 'weight', value: null, isPersons: true })
    work.answer(ask(work, 'Weight').key, 'kg')
    await settled(work)
    await work.add()
    expect(sentValues(deps.send)).toMatchObject([{ no_of_tonne: 12.5, travel: 1400 }])
  })

  it('points out a weight whose row gives a unit that is none', async () => {
    const { work, deps } = trucks('Weight', ['Kgs.', 'Nos', ''])
    await read(work)
    expect(ask(work, 'Weight')).toMatchObject({ kind: 'weight' })
    work.answer(ask(work, 'Weight').key, 'tonnes')
    await settled(work)
    expect(state(work)).toMatchObject({ issues: 1, ready: 2 })
    await work.add()
    expect(sentValues(deps.send).map((values) => values.no_of_tonne)).toEqual([12.5, 12500])
  })

  it('does not ask when the heading names it', async () => {
    const { work, deps } = trucks('Weight (kg)')
    await read(work)
    expect(state(work).open).toEqual([])
    await work.add()
    expect(sentValues(deps.send)).toMatchObject([{ no_of_tonne: 12.5 }])
  })

  it('shows the year a title gives, to be checked when it can be that of a standard', async () => {
    const titled = async (title: string) => {
      const { work } = start(
        {
          'Fuel.xlsx': [
            sheetOf('Fuel', `${title},,,\nPlant,Fuel,Unit,Qty\nPune Plant,LPG,litres,5`),
          ],
        },
        { columns: underTitle, question: byColumn(3) },
      )
      await read(work)
      return [...state(work).questions, ...state(work).matched].find((q) => q.kind === 'year')
    }
    expect(await titled('Fuel used in 2024')).toMatchObject({ value: '2024', sure: true })
    expect(await titled('As per ISO 14064-1:2018')).toMatchObject({ value: '2018', sure: false })
  })

  it('leaves out months whose headings name different units', async () => {
    const { work } = start(
      {
        'Power.xlsx': [
          sheetOf('Power', 'Plant,Fuel,Apr-25 (litres),May-25 (tonnes)\nPune Plant,LPG,5,6'),
        ],
      },
      {
        question: byColumn(2, 3),
        columns: vi.fn<Fakes['columns']>(() =>
          Promise.resolve({
            headerRow: 0,
            columns: ['@site', 'type', '@month_amount', '@month_amount'],
            monthAmountsFill: 'consumption',
            printed: {},
            error: '',
          }),
        ),
      },
    )
    await read(work)
    expect(state(work).outSheets).toMatchObject([
      { why: { why: 'otherUnit', wanted: 'litres', written: 'tonnes' } },
    ])
  })

  it('can still try a sheet again whose columns failed, after an answer about its file', async () => {
    const { deps } = start({})
    const columns = vi
      .fn<Fakes['columns']>((data) => deps.columns(data))
      .mockRejectedValueOnce(new Error('offline'))
    const sheet = (name: string, qty: number) =>
      sheetOf(name, `Plant,Fuel,Unit,Qty\nPune Plant,LPG,litres,${qty}`)
    const { work } = start({ 'Fuel.xlsx': [sheet('A', 5), sheet('B', 7)] }, { columns })
    await read(work)
    const year = state(work).questions.find((q) => q.kind === 'year')
    work.answer(year?.key ?? '', '2025')
    await settled(work)
    expect(state(work).outSheets).toMatchObject([{ why: { why: 'columnsFailed' } }])
    work.retry(state(work).outSheets[0].key)
    await settled(work)
    expect(state(work)).toMatchObject({ outSheets: [], ready: 2 })
  })

  it('applies an answer to a sheet that is still loading its form', async () => {
    let load: () => void = () => undefined
    const slow = new Promise<void>((go) => (load = go))
    const form = vi.fn<Fakes['form']>(async (code, year) => {
      if (code === 'Q2' && year === 2024) await slow
      return formOf()
    })
    const sheet = (name: string) =>
      sheetOf(name, 'Plant,Fuel,Unit,Qty,Year\nPune Plant,LPG,litres,5,2024')
    const { work, deps } = start(
      { 'Fuel.xlsx': [sheet('A'), sheet('B')] },
      {
        form,
        question: vi.fn<Fakes['question']>(({ sheetName }) =>
          Promise.resolve({
            kind: 'entries',
            reads: [
              {
                questionCode: sheetName === 'A' ? 'Q1' : 'Q2',
                methodology: '',
                name: '',
                columns: [3],
                rows: [],
              },
            ],
            error: '',
          }),
        ),
      },
    )
    await vi.waitFor(() => {
      expect(state(work).groups).toHaveLength(1)
      expect(form).toHaveBeenCalledWith('Q2', 2024)
    }, 10_000)
    work.answer(ask(work, 'Fuel.xlsx').key, '6')
    load()
    await settled(work)
    await work.add()
    expect(sentValues(deps.send).map(({ month }) => month)).toEqual(['6', '6'])
  })
})

describe('what counts twice', () => {
  it('knows a list again that also has a row of nothing in another unit', async () => {
    const { work } = start({
      'Fuel.xlsx': [
        sheetOf('Register', REGISTER),
        sheetOf('Copy', `${REGISTER}\nPune Plant,LPG,tonnes,0,16/04/2025`),
      ],
    })
    await read(work)
    const [first, second] = state(work).groups
    expect(first.ticked).toBe(true)
    expect(second).toMatchObject({ ticked: false, totals: [{ unit: 'litres', total: 18 }] })
    expect(second.repeats).toContain('Register')
  })

  it('leaves a sheet unticked whose amounts another one holds, and asks nothing about it', async () => {
    const { work, deps } = start({
      'Fuel.xlsx': [sheetOf('Register', REGISTER)],
      'Totals.xlsx': [
        sheetOf(
          'By month',
          `Plant,Fuel,Unit,Qty,Date
Everywhere,LPG,litres,11,15/04/2025
Everywhere,LPG,litres,7,15/05/2025`,
        ),
      ],
    })
    await read(work)
    const [first, second] = state(work).groups
    expect(first.ticked).toBe(true)
    expect(second.ticked).toBe(false)
    expect(second.repeats).toContain('Register')
    // Its site is open, but nobody has to say.
    expect(state(work).open).toEqual([])
    expect(state(work).ready).toBe(2)

    work.tick(second.id, true)
    expect(state(work).open).toHaveLength(1)
    work.tick(second.id, false)
    await work.add()
    expect(sentValues(deps.send)).toHaveLength(2)
  })

  it('takes one of two amounts of the same purchase', async () => {
    const { deps } = start({})
    const question = () =>
      Promise.resolve({
        kind: 'entries' as const,
        reads: [3, 5].map((column) => ({
          questionCode: 'Q1',
          methodology: '',
          name: column === 3 ? 'Received' : 'Issued',
          columns: [column],
          rows: [],
        })),
        error: '' as const,
      })
    const columns = (data: SheetColumnsIn) =>
      deps.columns(data).then((found) => ({
        ...found,
        columns: found.columns.map((use, c) =>
          c === data.amounts[0] ? 'consumption' : data.others.includes(c) ? '' : use,
        ),
      }))
    const { work } = start(
      {
        'Fuel.xlsx': [
          sheetOf(
            'Store',
            'Plant,Fuel,Unit,Received,Date,Issued\nPune Plant,LPG,litres,5,15/04/2025,4',
          ),
        ],
      },
      { question, columns },
    )
    await read(work)
    expect(state(work).groups.map((g) => [g.name, g.ticked])).toEqual([
      ['Received', true],
      ['Issued', false],
    ])
    expect(state(work).groups[1].sameRows).toContain('Received')
  })

  it('asks once about months that hold entries, and leaves them out', async () => {
    const { work, deps } = start(
      { 'Fuel.xlsx': [sheetOf('Register', REGISTER)] },
      { filled: () => Promise.resolve([{ siteId: 'pune', month: 4 }]) },
    )
    await read(work)
    expect(state(work).questions).toMatchObject([{ kind: 'filled', value: null, rows: 1 }])
    expect(await work.add()).toEqual({ added: 0, refused: 0 })
    work.answer('filled:', 'leave')
    expect(state(work).ready).toBe(1)
    await work.add()
    expect(sentValues(deps.send)).toMatchObject([{ site: 'delhi' }])
    expect(state(work).phase).toBe('done')
  })

  it('counts a faulty row of such a month once', async () => {
    const { work } = start(
      {
        'Fuel.xlsx': [
          sheetOf(
            'Register',
            'Plant,Fuel,Unit,Qty,Date\nPune Plant,LPG,litres,5 or 6,15/04/2025\nDelhi Office,LPG,litres,7,17/05/2025',
          ),
        ],
      },
      { filled: () => Promise.resolve([{ siteId: 'pune', month: 4 }]) },
    )
    await read(work)
    expect(state(work)).toMatchObject({ ready: 1, issues: 1 })
    work.answer('filled:', 'leave')
    expect(state(work).ready).toBe(1)
    expect(await work.add()).toEqual({ added: 1, refused: 0 })
  })

  it('does not go on while it can’t tell which months hold entries', async () => {
    const filled = vi
      .fn<Fakes['filled']>(() => Promise.resolve([{ siteId: 'pune', month: 4 }]))
      .mockRejectedValueOnce(new Error('offline'))
    const { work, deps } = start({ 'Fuel.xlsx': [sheetOf('Register', REGISTER)] }, { filled })
    await read(work)
    expect(state(work).checkFailed).toBe(true)
    expect(await work.add()).toEqual({ added: 0, refused: 0 })
    expect(deps.send).not.toHaveBeenCalled()
    work.checkAgain()
    await read(work)
    expect(state(work)).toMatchObject({ checkFailed: false, questions: [{ kind: 'filled' }] })
  })
})

describe('adding', () => {
  const refused = (batch: Batch): Outcome => ({
    kind: 'refused',
    messages: new Map(batch.rows.map((row) => [row.id, 'This site is closed'])),
  })
  const lost: Outcome = { kind: 'stopped', error: new Error('offline'), unsure: true }

  it('keeps the rows that were refused, and makes nothing a second time', async () => {
    const send = vi.fn((batch: Batch): Promise<Outcome> =>
      Promise.resolve(batch.rows[0].values.site === 'delhi' ? refused(batch) : { kind: 'saved' }),
    )
    const { work } = start(
      {
        'Fuel.xlsx': [sheetOf('Register', `${REGISTER}\nPune Plant,Diesel,litres,8,17/05/2025`)],
      },
      { send },
    )
    await read(work)
    const { key } = ask(work, 'Diesel')
    expect(await work.add()).toEqual({ added: 2, refused: 1 })
    expect(state(work)).toMatchObject({
      phase: 'rest',
      questions: [],
      matched: [],
      ready: 0,
      issues: 1,
    })
    const left = () => [...state(work).details.values()].flatMap((d) => [...d.rows.values()].flat())
    expect(left()).toMatchObject([{ serverError: 'This site is closed' }])

    // Closed: no answer, tick or file makes entries again.
    work.answer(key, 'mineral')
    work.tick(state(work).groups[0].id, false)
    work.addFiles([{ id: 'more', file: new File([''], 'Fuel.xlsx'), siteId: '' }])
    await settled(work)
    expect(left()).toHaveLength(1)
    expect(state(work).files).toHaveLength(1)

    // Put right by the person.
    work.setRows(
      state(work).groups[0].id,
      (rows) =>
        new Map(
          [...rows].map(([year, list]) => [
            year,
            list.map((row) => ({
              ...row,
              serverError: undefined,
              values: { ...row.values, site: 'pune' },
            })),
          ]),
        ),
    )
    expect(await work.add()).toEqual({ added: 1, refused: 0 })
    expect(state(work).phase).toBe('done')
  })

  it('sends a batch that got no answer again under the same name', async () => {
    const send = vi
      .fn<Fakes['send']>(() => Promise.resolve({ kind: 'saved' }))
      .mockResolvedValueOnce(lost)
    const { work } = start(
      {
        'Fuel.xlsx': [sheetOf('A', 'Plant,Fuel,Unit,Qty,Date\nPune Plant,LPG,litres,5,15/04/2025')],
      },
      { send },
    )
    await read(work)
    expect(await work.add()).toMatchObject({ added: 0, stopped: { unsure: true } })
    expect(state(work)).toMatchObject({ phase: 'rest', ready: 1 })
    expect(await work.add()).toMatchObject({ added: 1 })
    const [[first], [second]] = send.mock.calls
    expect(second.importId).toBe(first.importId)
  })

  it('goes on with the others when the server fails on one batch', async () => {
    const error = new ApiError({ type: 'about:blank', title: 'No', status: 500 })
    const send = vi
      .fn<Fakes['send']>(() => Promise.resolve({ kind: 'saved' }))
      .mockResolvedValueOnce({ kind: 'stopped', error, unsure: true })
    const { work } = start({ 'Fuel.xlsx': [sheetOf('Register', REGISTER)] }, { send })
    await read(work)
    expect(await work.add()).toMatchObject({ added: 1, stopped: { unsure: true } })
    expect(send).toHaveBeenCalledTimes(2)
  })

  it('has the answers remembered that a person gave or let stand', async () => {
    const { work, deps } = start(
      {
        'Fuel.xlsx': [
          sheetOf(
            'April',
            `Plant,Fuel,Unit,Qty,Date
RND,Diesel,litres,5,15/04/2025
Pune Plant,HSD,litres,6,15/04/2025
Pune Plant,Walking,litres,7,15/04/2025`,
          ),
        ],
      },
      { remember: vi.fn(() => Promise.reject(new Error('offline'))) },
    )
    await read(work)
    work.answer(ask(work, 'RND').key, 'delhi')
    await work.add()
    expect(deps.remember).toHaveBeenCalledTimes(1)
    expect(deps.remember).toHaveBeenCalledWith(
      expect.arrayContaining([
        { question: '', field: 'site', text: 'rnd', value: 'delhi' },
        { question: 'Q1', field: 'type', text: 'diesel', value: 'blend' },
      ]),
    )
    expect(vi.mocked(deps.remember).mock.calls[0][0]).toHaveLength(2)
    expect(state(work).phase).toBe('done')
  })

  it('has no guess remembered that the list kept back', async () => {
    const many = Array.from({ length: 14 }, (_, n) => `Pune Plant,Fuel ${n},litres,5,15/04/2025`)
    const book = {
      'Fuel.xlsx': [sheetOf('April', ['Plant,Fuel,Unit,Qty,Date', ...many].join('\n'))],
    }
    const words = vi.fn<Fakes['words']>(({ groups }) =>
      Promise.resolve({
        matches: groups.map((group) =>
          group.words.map(() => ({ option: 0, sure: false, leaveOut: false })),
        ),
        error: '',
      }),
    )
    const kept = start(book, { words })
    await read(kept.work)
    await kept.work.add()
    expect(vi.mocked(kept.deps.remember).mock.calls[0][0]).toHaveLength(12)
    const seen = start(book, { words })
    await read(seen.work)
    seen.work.seeAll()
    await seen.work.add()
    expect(vi.mocked(seen.deps.remember).mock.calls[0][0]).toHaveLength(14)
  })

  it('keeps the rows a person changed, whatever is answered afterwards', async () => {
    const { work, deps } = start({
      'Fuel.xlsx': [
        sheetOf('April', 'Plant,Fuel,Unit,Qty,Date\nPune Plant,Diesel,litres,5,15/04/2025'),
      ],
    })
    await read(work)
    const { key } = ask(work, 'Diesel')
    const [group] = state(work).groups
    work.setRows(
      group.id,
      (rows) =>
        new Map(
          [...rows].map(([year, list]) => [
            year,
            list.map((row) => ({ ...row, values: { ...row.values, consumption: 50 } })),
          ]),
        ),
    )
    work.answer(key, 'mineral')
    await settled(work)
    expect(state(work).groups).toMatchObject([{ edited: true, totals: [{ total: 50 }] }])
    await work.add()
    expect(sentValues(deps.send)).toMatchObject([{ consumption: 50, type: 'blend' }])
  })
})

describe('trips', () => {
  const FORM = {
    fields: [
      { id: 'origin_airport', type: 'text', label: 'From' },
      { id: 'destination_airport', type: 'text', label: 'To' },
      {
        id: 'no_of_passenger',
        type: 'number',
        label: 'Passengers',
        validation: { required: true },
      },
      { id: 'travel', type: 'number', label: 'Distance', validation: { required: true } },
    ],
    emissionFactors: {},
  } as unknown as FormConfig
  const FLIGHTS = 'Plant,From,To,Date\nPune Plant,BOM,DEL,15/04/2025'

  it('takes a flight’s distance from its airports, for one passenger', async () => {
    const { work, deps } = start(
      { 'Trips.xlsx': [sheetOf('Flights', FLIGHTS)] },
      {
        question: () =>
          Promise.resolve({
            kind: 'entries' as const,
            reads: [{ questionCode: 'Q10', methodology: '', name: '', columns: [2], rows: [] }],
            error: '' as const,
          }),
        columns: () =>
          Promise.resolve({
            headerRow: 0,
            columns: ['@site', 'origin_airport', 'destination_airport', '@date'],
            monthAmountsFill: '',
            printed: {},
            error: '' as const,
          }),
        form: () => Promise.resolve(FORM),
      },
    )
    await read(work)
    const [people] = state(work).questions
    expect(people).toMatchObject({ kind: 'count', value: '1', text: 'Passengers' })
    work.answer(people.key, '3')
    await settled(work)
    await work.add()
    const [values] = sentValues(deps.send)
    expect(values).toMatchObject({ travel: 1148, no_of_passenger: 3 })
    // The server would take it before passengers by distance.
    expect(values).not.toHaveProperty('consumption')
  })
})

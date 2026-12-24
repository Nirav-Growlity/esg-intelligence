import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import {
  act,
  cleanup,
  configure,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from '@testing-library/react'
import { IntlProvider } from 'use-intl'
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '@/api/fetcher'
import type { BulkCreateIn, SheetColumnsIn, SheetWordsIn } from '@/api/generated/model'
import { openAddData, resetAddData, useAddData } from '@/lib/assistant/add-data'
import { messagesFor } from '@/lib/messages'

import AddDataWindow from './window'

const api = vi.hoisted(() => ({
  question: vi.fn(),
  columns: vi.fn(),
  words: vi.fn(),
  form: vi.fn(),
  months: vi.fn(),
  save: vi.fn(),
  features: {},
}))
const toast = vi.hoisted(() => ({ success: vi.fn(), error: vi.fn() }))

vi.mock('sonner', () => ({ toast }))
vi.mock('@tanstack/react-router', () => ({ Link: () => null }))
vi.mock('@/lib/session', () => ({
  useFeatures: () => api.features,
  useSession: () => ({ org: { documentsEnabled: true, measurementYear: '2025' } }),
}))
vi.mock('@/api/generated/assistant/assistant', () => ({
  assistantSheetQuestion: api.question,
  assistantSheetColumns: api.columns,
  assistantSheetWords: api.words,
}))
vi.mock('@/api/generated/ghg/ghg', async (original) => ({
  ...(await original<typeof import('@/api/generated/ghg/ghg')>()),
  ghgFormConfig: api.form,
  ghgFilledMonths: api.months,
  ghgBulkCreateEntries: api.save,
}))
vi.mock('@/api/generated/sites/sites', async (original) => ({
  ...(await original<typeof import('@/api/generated/sites/sites')>()),
  useSitesList: () => ({ data: { items: SITES } }),
}))
vi.mock('@/api/generated/geo/geo', () => ({
  useGeoCountries: () => ({ data: [{ code: 'IN', name: 'India' }] }),
}))
vi.mock('@/api/generated/documents/documents', async (original) => ({
  ...(await original<typeof import('@/api/generated/documents/documents')>()),
  useDocumentsList: () => ({ data: { items: [] } }),
}))

const SITES = [
  { id: 'pune', name: 'Pune Plant', country: 'IN' },
  { id: 'delhi', name: 'Delhi Office', country: 'IN' },
]
const FORM = {
  fields: [
    {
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
    },
    {
      id: 'unit',
      type: 'select',
      label: 'Unit',
      options: { resolver: 'getAvailableUnits', dependsOn: ['type'] },
      validation: { required: true },
    },
    { id: 'consumption', type: 'number', label: 'Consumption', validation: { required: true } },
  ],
}
const units = { litres: { label: 'litres' }, kwh: { label: 'kWh' } }
const FACTORS = {
  diesel: { 2025: units },
  lpg: { 2025: units, 2026: { ...units, kg: { label: 'kg' } } },
}

const CSV = `Plant,Fuel,Unit,Qty,Date
Pune Plant,HSD,Ltr,100,15/04/2025
Pune Plant,HSD,Ltr,40.5,16/05/2025
Delhi Office,HSD,Ltr,1200 kWh,17/05/2025
Total,,,140.5,`

// Each test takes a file through several steps, and on a busy machine each step takes seconds.
vi.setConfig({ testTimeout: 30_000 })

// The spreadsheet reader comes with the first file.
beforeAll(async () => {
  configure({ asyncUtilTimeout: 5_000 })
  await import('xlsx')
}, 30_000)

beforeAll(() => {
  window.matchMedia = (query: string) =>
    ({
      matches: false,
      media: query,
      addEventListener: () => undefined,
      removeEventListener: () => undefined,
    }) as unknown as MediaQueryList
  window.ResizeObserver = class {
    observe() {}
    unobserve() {}
    disconnect() {}
  }
  Element.prototype.scrollIntoView = () => undefined
  Element.prototype.getAnimations = () => []
})

beforeEach(() => {
  api.features = {
    ghg: 'enabled',
    'ghg.bulk_import': 'enabled',
    'ghg.scope1': 'enabled',
    'ghg.scope1.defra': 'enabled',
    'ghg.scope2': 'enabled',
  }
  api.question.mockResolvedValue({ questionCode: 'Q1', methodology: '', error: '' })
  api.columns.mockResolvedValue({
    headerRow: 0,
    columns: ['@site', 'type', 'unit', 'consumption', '@date'],
    monthAmountsFill: '',
    printed: {},
    error: '',
  })
  api.words.mockImplementation((asked: SheetWordsIn) =>
    Promise.resolve({
      // The first option each: diesel, then litres or kWh by name.
      matches: asked.groups.map((g) =>
        g.words.map(() => g.options.findIndex((o) => /^(Diesel|litres)/.test(o))),
      ),
      error: '',
    }),
  )
  api.form.mockResolvedValue({ form: FORM, emissionFactors: FACTORS })
  api.months.mockResolvedValue({ items: [] })
  api.save.mockResolvedValue({})
})

afterEach(() => {
  cleanup()
  act(resetAddData)
  vi.resetAllMocks()
})

function show(csv: string | File = CSV) {
  render(
    <QueryClientProvider
      client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
    >
      <IntlProvider locale="en" timeZone="UTC" messages={messagesFor('en')}>
        <AddDataWindow />
      </IntlProvider>
    </QueryClientProvider>,
  )
  act(() => openAddData([typeof csv === 'string' ? new File([csv], 'Fuel.csv') : csv]))
}
const button = (name: RegExp | string) => screen.findByRole('button', { name })
const press = async (name: RegExp | string) => {
  const found = await button(name)
  // Adding waits until the months that hold entries are known.
  await waitFor(() => expect(found).toHaveProperty('disabled', false))
  fireEvent.click(found)
}

describe('adding a spreadsheet', () => {
  it('goes from its columns over its names to saved entries', async () => {
    show()

    await screen.findByText('Plant')
    const sent = api.columns.mock.calls[0][0] as SheetColumnsIn
    expect(sent.question).toBe('Q1')
    expect(sent.fields.map((f) => f.id)).toEqual(['type', 'unit', 'consumption'])
    await press('Next')

    // Suggested once each, however many rows hold them.
    expect(await screen.findByText('HSD')).toBeTruthy()
    expect(screen.getByText('Ltr')).toBeTruthy()
    expect(screen.getAllByText('Suggested')).toHaveLength(2)
    await press('Next')

    expect(await screen.findByText('Total row 5')).toBeTruthy()
    expect(screen.getByText(/Consumption must be a number/)).toBeTruthy()
    expect(screen.getByText('Consumption: 140.5 litres')).toBeTruthy()
    await press('Add 2 entries')

    await waitFor(() => expect(toast.success).toHaveBeenCalledWith('2 entries added'))
    expect(api.save).toHaveBeenCalledTimes(1)
    expect(api.save.mock.calls[0][0]).toMatchObject({
      siteId: 'pune',
      questionCode: 'Q1',
      once: true,
      entries: [
        { type: 'diesel', unit: 'litres', consumption: 100, year: '2025', month: '4' },
        { type: 'diesel', unit: 'litres', consumption: 40.5, year: '2025', month: '5' },
      ],
    })
    // The row that needs a person stays, and nothing can make the saved ones again.
    expect(useAddData.getState()).toMatchObject({ open: true, view: { kind: 'sheet' } })
    expect(screen.queryByRole('button', { name: 'Back' })).toBeNull()

    await press('Remove the row with issues')
    await press('Remove')
    await waitFor(() => expect(useAddData.getState().open).toBe(false))
  })

  it('says when it cannot tell which months hold entries, and asks again', async () => {
    api.months.mockRejectedValueOnce(new Error('offline'))
    api.months.mockResolvedValue({ items: [{ siteId: 'pune', month: 4 }] })
    show('Plant,Fuel,Unit,Qty,Date\nPune Plant,LPG,litres,5,15/04/2025')
    await screen.findByText('Plant')
    await press('Next')
    expect(
      await screen.findByText('Could not check which months already have entries.'),
    ).toBeTruthy()
    await press('Try again')
    expect(await screen.findByText('1 row is for a month that already has entries')).toBeTruthy()
  })

  it('moves to what is missing, and to the file’s name with each step', async () => {
    api.columns.mockResolvedValue({
      headerRow: 0,
      columns: ['', 'type', 'unit', 'consumption', '@date'],
      monthAmountsFill: '',
      printed: {},
      error: '',
    })
    show('Plant,Fuel,Unit,Qty,Date\nA,HSD,litres,5,15/04/2025')
    await screen.findByText('Plant')
    expect(document.activeElement).toBe(screen.getByRole('heading', { name: 'Fuel.csv' }))
    await press('Next')
    expect(document.activeElement?.id).toBe('sheet-site')
  })

  it('asks only for the entry type while it has none', async () => {
    api.question.mockResolvedValue({ questionCode: '', methodology: '', error: 'unavailable' })
    show()
    await screen.findByText(/could not read this sheet/)
    await press('Next')
    expect(screen.getByText('Choose what these rows are about')).toBeTruthy()
    expect(screen.queryByText('Choose the column that holds the amounts')).toBeNull()
    expect(document.activeElement?.id).toBe('sheet-question')
  })

  it('tells a missing form from one that did not load', async () => {
    api.form.mockRejectedValueOnce(new Error('offline'))
    show()
    await press('Try again')
    expect(await screen.findByText('Plant')).toBeTruthy()
    expect(screen.queryByText(/There is no form/)).toBeNull()
  })

  it('asks for another year when the entry type has no form for this one', async () => {
    api.form.mockRejectedValue(new ApiError({ type: 'about:blank', title: 'No', status: 404 }))
    show()
    expect(await screen.findByText(/There is no form/)).toBeTruthy()
    await press('Next')
    expect(document.activeElement?.id).toBe('sheet-year')
  })

  it('does not go on without the form', async () => {
    api.form.mockRejectedValue(new Error('offline'))
    show()
    await button('Try again')
    expect(await button('Next')).toHaveProperty('disabled', true)
  })

  it('keeps the focus in a cell while it is typed in', async () => {
    show('Plant,Fuel,Unit,Qty,Date\nPune Plant,LPG,litres,5,15/04/2025')
    await screen.findByText('Plant')
    await press('Next')
    const cell = await screen.findByDisplayValue('5')
    cell.focus()
    fireEvent.change(cell, { target: { value: '56' } })
    expect(await screen.findByText('Consumption: 56 litres')).toBeTruthy()
    expect(document.activeElement).toBe(cell)
  })

  it('adds the other batches when the server fails on one', async () => {
    api.save.mockRejectedValueOnce(new ApiError({ type: 'about:blank', title: 'No', status: 500 }))
    show(`Plant,Fuel,Unit,Qty,Date
Pune Plant,LPG,litres,5,15/04/2025
Delhi Office,LPG,litres,6,15/04/2025`)
    await screen.findByText('Plant')
    await press('Next')
    await press('Add 2 entries')
    await waitFor(() => expect(toast.success).toHaveBeenCalledWith('1 entry added'))
    expect(api.save).toHaveBeenCalledTimes(2)
    expect(toast.error).toHaveBeenCalledTimes(1)

    // Under the same name, so that the server can tell whether it has them.
    await press('Add 1 entry')
    await waitFor(() => expect(useAddData.getState().open).toBe(false))
    const sent = api.save.mock.calls.map(([batch]) => (batch as BulkCreateIn).importId)
    expect(sent[2]).toBe(sent[0])
  })

  it('names the rows it leaves out because the workbook hides them', async () => {
    const { utils, write } = await import('xlsx')
    const sheet = utils.aoa_to_sheet([
      ['Plant', 'Fuel', 'Unit', 'Qty', 'Date'],
      ['Pune Plant', 'LPG', 'litres', 5, '15/04/2025'],
      ['Pune Plant', 'LPG', 'litres', 900, '15/05/2025'],
    ])
    sheet['!rows'] = [{}, {}, { hidden: true }]
    const book = utils.book_new(sheet, 'Fuel')
    show(new File([write(book, { type: 'array', bookType: 'xlsx' }) as ArrayBuffer], 'Fuel.xlsx'))
    await screen.findByText('Plant')
    await press('Next')
    expect(await screen.findByText('Hidden row 3')).toBeTruthy()
    expect(screen.getByText('Consumption: 5 litres')).toBeTruthy()
  })

  it('tells the same name in two years apart when their lists differ', async () => {
    show(`Plant,Fuel,Unit,Qty,Date
Pune Plant,LPG,Ltr,5,15/04/2025
Pune Plant,LPG,Ltr,6,15/04/2026`)
    await screen.findByText('Plant')
    await press('Next')
    expect(await screen.findByLabelText('Ltr, 2025')).toBeTruthy()
    expect(screen.getByLabelText('Ltr, 2026')).toBeTruthy()
  })

  it('closes once every entry is added', async () => {
    show('Plant,Fuel,Unit,Qty,Date\nPune Plant,LPG,litres,5,15/04/2025')
    await screen.findByText('Plant')
    await press('Next')
    await press('Add 1 entry')
    await waitFor(() =>
      expect(useAddData.getState()).toMatchObject({ open: false, view: { kind: 'start' } }),
    )
    expect(api.words).not.toHaveBeenCalled()
  })

  it('points out rows for months that hold entries, and takes them out', async () => {
    api.months.mockResolvedValue({ items: [{ siteId: 'pune', month: 4 }] })
    show()
    await screen.findByText('Plant')
    await press('Next')
    await screen.findByText('HSD')
    await press('Next')
    expect(await screen.findByText('1 row is for a month that already has entries')).toBeTruthy()
    await press('Remove this row')
    await press('Remove')
    await press('Add 1 entry')
    await waitFor(() => expect(api.save).toHaveBeenCalledTimes(1))
  })

  it('adds up and checks all the years it will add, not only the one on show', async () => {
    api.months.mockImplementation(({ year }: { year: number }) =>
      Promise.resolve({ items: [{ siteId: 'pune', month: year === 2025 ? 4 : 1 }] }),
    )
    show(`Plant,Fuel,Unit,Qty,Date
Pune Plant,LPG,litres,5,15/04/2025
Pune Plant,LPG,litres,6,15/05/2025
Pune Plant,LPG,litres,9 kWh,16/05/2025
Pune Plant,LPG,litres,7,15/01/2026`)
    await screen.findByText('Plant')
    await press('Next')
    expect(await screen.findByText('Consumption: 18 litres')).toBeTruthy()
    // By the number the person finds it under in the file.
    expect(screen.getByText('Row 3 (row 4 of the file):')).toBeTruthy()
    expect(await screen.findByText('2 rows are for a month that already has entries')).toBeTruthy()
    await press('Remove these rows')
    await press('Remove')
    expect(await button('Add 1 entry')).toBeTruthy()
  })

  it('asks for what the sheet leaves open before it goes on', async () => {
    api.columns.mockResolvedValue({
      headerRow: 0,
      columns: ['', 'type', 'unit', 'consumption', '@date'],
      monthAmountsFill: '',
      printed: {},
      error: '',
    })
    show('Plant,Fuel,Unit,Qty,Date\nA,LPG,litres,5,03/04/2025')
    await screen.findByText('Plant')
    await press('Next')
    expect(
      screen.getByText('Choose the site of these rows, or the column that names it'),
    ).toBeTruthy()
    expect(screen.getByText('Choose how the dates are written')).toBeTruthy()
    expect(screen.getByText('03/04/2025 means')).toBeTruthy()
  })

  it('asks how the amounts are written when the file doesn’t tell', async () => {
    show('Plant;Fuel;Unit;Qty;Date\nPune Plant;LPG;litres;1.234;15/04/2025')
    await screen.findByText('Plant')
    await press('Next')
    expect(screen.getByText('1.234 means')).toBeTruthy()
    expect(screen.getByText('Choose how the amounts are written')).toBeTruthy()
    expect(document.activeElement?.id).toBe('sheet-mark')
    fireEvent.click(screen.getByLabelText('1.234 means'))
    const whole = await screen.findByRole('option', { name: '1234, a whole number' })
    fireEvent.pointerDown(whole, { pointerType: 'mouse' })
    fireEvent.mouseUp(whole)
    fireEvent.click(whole)
    await press('Next')
    expect(await screen.findByText('Consumption: 1,234 litres')).toBeTruthy()
  })

  it('lets the person match the columns when the assistant can’t', async () => {
    api.columns.mockResolvedValue({
      headerRow: null,
      columns: [],
      monthAmountsFill: '',
      printed: {},
      error: 'unavailable',
    })
    show()
    expect(await screen.findByText(/could not match the columns/)).toBeTruthy()
    expect(screen.getByText('Plant')).toBeTruthy()
    await press('Next')
    expect(screen.getByText('Choose the column that holds the amounts')).toBeTruthy()
  })

  it('asks before a sheet with work in it is left', async () => {
    show()
    await screen.findByText('Plant')
    await press('Next')
    await screen.findByText('HSD')
    await press('All files')
    const question = await screen.findByRole('alertdialog')
    fireEvent.click(within(question).getByRole('button', { name: 'Leave' }))
    await waitFor(() => expect(useAddData.getState().view).toEqual({ kind: 'start' }))
  })

  it('takes one spreadsheet at a time', async () => {
    show()
    await screen.findByText('Plant')
    act(() => openAddData([new File([CSV], 'Second.csv')]))
    await waitFor(() =>
      expect(toast.error).toHaveBeenCalledWith(expect.stringContaining('Fuel.csv is still open')),
    )
  })

  it('refuses a spreadsheet where the plan has no bulk import', async () => {
    api.features = { ghg: 'enabled' }
    show()
    await waitFor(() =>
      expect(toast.error).toHaveBeenCalledWith(expect.stringContaining("Fuel.csv can't be read")),
    )
    expect(useAddData.getState().view).toEqual({ kind: 'start' })
  })
})

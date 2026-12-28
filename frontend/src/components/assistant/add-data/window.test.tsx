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
import type { BulkCreateIn, SheetSample, SheetWordsIn } from '@/api/generated/model'
import { openAddData, resetAddData, useAddData } from '@/lib/assistant/add-data'
import { messagesFor } from '@/lib/messages'

import AddDataWindow from './window'

const api = vi.hoisted(() => ({
  question: vi.fn(),
  columns: vi.fn(),
  words: vi.fn(),
  answers: vi.fn(),
  remember: vi.fn(),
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
  assistantSheetAnswers: api.answers,
  assistantRememberSheetAnswers: api.remember,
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
          { value: 'blend', label: 'Diesel (average biofuel blend)' },
          { value: 'mineral', label: 'Diesel (100% mineral diesel)' },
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
  blend: { 2025: units },
  mineral: { 2025: units },
  lpg: { 2025: units, 2026: { ...units, kg: { label: 'kg' } } },
}

const CSV = `Plant,Fuel,Unit,Qty,Date
Pune Plant,Diesel,litres,100,15/04/2025
Pune Plant,Diesel,litres,40.5,16/04/2025
RND,Diesel,litres,12,17/05/2025
Total,,,152.5,`

const NOTHING = { kind: 'other', reads: [], error: '' }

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
  api.question.mockImplementation(({ fileName }: SheetSample) =>
    Promise.resolve(
      fileName.startsWith('Notes')
        ? NOTHING
        : {
            kind: 'entries',
            reads: [{ questionCode: 'Q1', methodology: '', name: '', columns: [3], rows: [] }],
            error: '',
          },
    ),
  )
  api.columns.mockResolvedValue({
    headerRow: 0,
    columns: ['@site', 'type', 'unit', 'consumption', '@date'],
    monthAmountsFill: '',
    printed: {},
    error: '',
  })
  // The ordinary diesel, to be looked at.
  api.words.mockImplementation((asked: SheetWordsIn) =>
    Promise.resolve({
      matches: asked.groups.map((g) =>
        g.words.map(() => ({
          option: g.options.findIndex((o) => /^(Diesel|litres)/.test(o)),
          sure: false,
          leaveOut: false,
        })),
      ),
      error: '',
    }),
  )
  api.answers.mockResolvedValue({ items: [] })
  api.remember.mockResolvedValue({})
  api.form.mockResolvedValue({ form: FORM, emissionFactors: FACTORS })
  api.months.mockResolvedValue({ items: [] })
  api.save.mockResolvedValue({})
})

afterEach(() => {
  cleanup()
  act(resetAddData)
  vi.resetAllMocks()
})

function show(...files: File[]) {
  render(
    <QueryClientProvider
      client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
    >
      <IntlProvider locale="en" timeZone="UTC" messages={messagesFor('en')}>
        <AddDataWindow />
      </IntlProvider>
    </QueryClientProvider>,
  )
  act(() => openAddData(files.length ? files : [new File([CSV], 'Fuel.csv')]))
}

const button = (name: string | RegExp) => screen.findByRole('button', { name })
async function press(name: string | RegExp) {
  const found = await button(name)
  await waitFor(() => expect(found).toHaveProperty('disabled', false))
  fireEvent.click(found)
}
/** Opens a list and takes one of its options. */
async function choose(label: string | RegExp, option: string) {
  fireEvent.click(await screen.findByLabelText(label))
  const found = await screen.findByRole('option', { name: option })
  fireEvent.pointerDown(found, { pointerType: 'mouse' })
  fireEvent.mouseUp(found)
  fireEvent.click(found)
}
const clean = (rows = '5,15/04/2025') => `Plant,Fuel,Unit,Qty,Date\nPune Plant,LPG,litres,${rows}`
const sent = () => api.save.mock.calls.map(([data]) => data as BulkCreateIn)

describe('the window for spreadsheets', () => {
  it('takes a file from its open answers to added entries', async () => {
    show()
    expect(await screen.findByText('Check these answers')).toBeTruthy()
    expect(await screen.findByText('2 entries')).toBeTruthy()
    // The site is the person's to say, and the guess stands to be looked at.
    expect(screen.getByLabelText(/^RND, Site/).textContent).toContain('Choose a site')
    expect(screen.getByLabelText(/^Diesel, Fuel/).textContent).toContain('average biofuel blend')
    expect(await screen.findByText('1 answer is missing')).toBeTruthy()

    // Adding leads to what is missing.
    await press('Add 2 entries')
    expect(document.activeElement).toBe(screen.getByLabelText(/^RND, Site/))
    expect(api.save).not.toHaveBeenCalled()

    await choose(/^RND, Site/, 'Delhi Office')
    expect(await screen.findByText('Ready')).toBeTruthy()
    await press('Add 2 entries')
    await waitFor(() => expect(toast.success).toHaveBeenCalledWith('2 entries added'))
    expect(sent()).toMatchObject([
      {
        siteId: 'pune',
        questionCode: 'Q1',
        once: true,
        entries: [
          {
            type: 'blend',
            unit: 'litres',
            consumption: 140.5,
            year: '2025',
            month: '4',
          },
        ],
      },
      { siteId: 'delhi', entries: [{ consumption: 12, month: '5' }] },
    ])
    await waitFor(() =>
      expect(useAddData.getState()).toMatchObject({ open: false, view: { kind: 'start' } }),
    )
    expect(api.remember).toHaveBeenCalledWith(
      {
        answers: expect.arrayContaining([
          { question: '', field: 'site', text: 'rnd', value: 'delhi' },
          { question: 'Q1', field: 'type', text: 'diesel', value: 'blend' },
        ]) as unknown,
      },
      { dryRun: false },
    )
  })

  it('shows several files at once, and what is left out with why', async () => {
    show(
      new File([clean()], 'Fuel.csv'),
      new File([clean('7,15/05/2025')], 'More.csv'),
      new File([clean('9,15/06/2025')], 'Notes.csv'),
    )
    expect(await screen.findByRole('heading', { name: '3 spreadsheets' })).toBeTruthy()
    expect(await button('Add 2 entries')).toBeTruthy()
    // Nothing to ask.
    expect(screen.queryByText('Check these answers')).toBeNull()
    await press(/^Left out/)
    expect(await screen.findByText('No entry type fits')).toBeTruthy()

    // Another one joins them.
    act(() => openAddData([new File([clean('8,15/07/2025')], 'July.csv')]))
    expect(await button('Add 3 entries')).toBeTruthy()
  })

  it('has a sheet read that was left out', async () => {
    show(new File([clean()], 'Notes.csv'))
    // The list is open when there is nothing else.
    await press('Read it anyway')
    expect((await screen.findAllByText('Choose what these rows are about')).length).toBe(2)
    await choose('Entry type', 'Stationary Combustion')
    await screen.findByText('Plant')
    await press('Use these columns')
    expect(await button('Add 1 entry')).toBeTruthy()
  })

  it('leaves out a sheet whose tick is taken away', async () => {
    show(new File([clean()], 'Fuel.csv'), new File([clean('7,15/05/2025')], 'More.csv'))
    await button('Add 2 entries')
    fireEvent.click(screen.getByRole('checkbox', { name: /More\.csv/ }))
    await press('Add 1 entry')
    await waitFor(() => expect(sent()).toMatchObject([{ entries: [{ consumption: 5 }] }]))
    expect(sent()).toHaveLength(1)
  })

  it('opens the rows of a sheet, and keeps what is changed there', async () => {
    show(new File([clean()], 'Fuel.csv'))
    await press(/^Stationary Combustion/)
    const opener = await button('Rows')
    fireEvent.click(opener)
    const cell = await screen.findByDisplayValue('5')
    cell.focus()
    fireEvent.change(cell, { target: { value: '56' } })
    expect(document.activeElement).toBe(cell)
    await press('Done')
    expect(document.activeElement).toBe(opener)
    expect(await screen.findByText('Changed')).toBeTruthy()
    await press('Add 1 entry')
    await waitFor(() => expect(sent()).toMatchObject([{ entries: [{ consumption: 56 }] }]))
  })

  it('opens the columns of a sheet, and says what is missing in them', async () => {
    show(new File([clean()], 'Fuel.csv'))
    await press(/^Stationary Combustion/)
    await press('Columns')
    await choose('Qty', 'Not used')
    await press('Use these columns')
    expect(screen.getByText('Choose the column that holds the amounts')).toBeTruthy()
    await choose('Qty', 'Consumption')
    await press('Use these columns')
    expect(await button('Add 1 entry')).toBeTruthy()
  })

  it('keeps the rows that were refused, to be put right', async () => {
    api.save.mockRejectedValueOnce(
      new ApiError({ type: 'about:blank', title: 'No', status: 403, detail: 'The site is closed' }),
    )
    show(new File([`${clean()}\nDelhi Office,LPG,litres,6,15/04/2025`], 'Fuel.csv'))
    await press('Add 2 entries')
    await waitFor(() => expect(toast.error).toHaveBeenCalledWith('1 row was not added'))
    expect(toast.success).toHaveBeenCalledWith('1 entry added')
    expect(useAddData.getState().open).toBe(true)
    // Closed to other files now.
    act(() => openAddData([new File([clean()], 'Late.csv')]))
    await waitFor(() =>
      expect(toast.error).toHaveBeenCalledWith(expect.stringContaining("Late.csv can't be added")),
    )

    await press(/^Stationary Combustion/)
    await press('Rows')
    expect(await screen.findByText(/The site is closed/)).toBeTruthy()
    await press('Remove the row with issues')
    await press('Remove')
    await waitFor(() => expect(useAddData.getState().open).toBe(false))
  })

  it('asks once about months that hold entries', async () => {
    api.months.mockRejectedValueOnce(new Error('offline'))
    api.months.mockResolvedValue({ items: [{ siteId: 'pune', month: 4 }] })
    show(new File([`${clean()}\nPune Plant,LPG,litres,6,15/05/2025`], 'Fuel.csv'))
    expect(
      await screen.findByText('Could not check which months already have entries.'),
    ).toBeTruthy()
    await press('Try again')
    await choose(/^Months that already have entries/, 'Leave these out')
    await press('Add 1 entry')
    await waitFor(() => expect(sent()).toMatchObject([{ entries: [{ consumption: 6 }] }]))
  })

  it('says which sheet could not be read, and reads it again', async () => {
    api.question.mockRejectedValueOnce(new Error('offline'))
    show(new File([clean()], 'Fuel.csv'))
    expect(await screen.findByText('1 sheet could not be read.')).toBeTruthy()
    fireEvent.click(screen.getAllByRole('button', { name: 'Try again' })[0])
    expect(await button('Add 1 entry')).toBeTruthy()
  })

  it('says why a file can’t be opened', async () => {
    show(new File([''], 'Empty.csv'))
    expect(await screen.findByText(/This file has no rows/)).toBeTruthy()
  })

  it('asks before entries that are not added are left', async () => {
    show()
    await button('Add 2 entries')
    await press('All files')
    const question = await screen.findByRole('alertdialog')
    fireEvent.click(within(question).getByRole('button', { name: 'Leave' }))
    await waitFor(() => expect(useAddData.getState().view).toEqual({ kind: 'start' }))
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

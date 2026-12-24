import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { type ReactNode, useState } from 'react'
import { IntlProvider } from 'use-intl'
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'

import type { EmissionsResult, EntriesResult, GapsResult, SessionOut } from '@/api/generated/model'
import { Dialog, DialogContent, DialogTitle } from '@/components/ui/dialog'
import { SidebarProvider } from '@/components/ui/sidebar'
import { openAddData, useAddData } from '@/lib/assistant/add-data'
import { type ChatMessage, resetChat, startNew, useChat } from '@/lib/assistant/chat'
import { messagesFor } from '@/lib/messages'
import { sessionQuery } from '@/lib/session'

import { Assistant, AssistantLauncher } from './assistant'

const api = vi.hoisted(() => ({ ask: vi.fn(), list: vi.fn(), remove: vi.fn(), open: vi.fn() }))
const toast = vi.hoisted(() => ({ error: vi.fn() }))

vi.mock('sonner', () => ({ toast }))

vi.mock('@/api/generated/assistant/assistant', () => ({
  assistantAsk: api.ask,
  assistantConversation: api.open,
  getAssistantConversationsQueryKey: () => ['conversations'],
  useAssistantConversations: api.list,
  useAssistantDeleteConversation: () => ({ mutateAsync: api.remove }),
}))
vi.mock('@tanstack/react-router', async (original) => ({
  ...(await original<typeof import('@tanstack/react-router')>()),
  Link: ({
    to,
    params = {},
    search = {},
    children,
    ...rest
  }: {
    to: string
    params?: Record<string, string>
    search?: Record<string, string>
    children?: ReactNode
  }) => (
    <a
      href={`${to.replace(/\$(\w+)/g, (_, key: string) => params[key])}?${new URLSearchParams(search)}`}
      {...rest}
    >
      {children}
    </a>
  ),
  useNavigate: () => vi.fn(),
  useRouter: () => ({
    state: { location: { pathname: '/intensity-metrics', search: {}, state: {} } },
  }),
}))
vi.mock('@/components/charts/echart', () => ({
  EChart: ({ label }: { label: string }) => <div role="img" aria-label={label} />,
}))

let broken = false

/** The window's place in the page: a dialog that lists what it was given and holds a note. */
function StandIn() {
  const { open, waiting } = useAddData()
  const [note, setNote] = useState('')
  if (broken) throw new Error('broken')
  return (
    <Dialog open={open} onOpenChange={(shown) => useAddData.setState({ open: shown })}>
      <DialogContent>
        <DialogTitle>Add data</DialogTitle>
        <input aria-label="Note" value={note} onChange={(event) => setNote(event.target.value)} />
        {waiting.map((file) => (
          <p key={file.name}>{file.name}</p>
        ))}
      </DialogContent>
    </Dialog>
  )
}
vi.mock('./add-data/window', () => ({ default: () => <StandIn /> }))

let wide = true
let documentsEnabled = true

beforeAll(() => {
  window.matchMedia = (query: string) =>
    ({
      matches: query.includes('min-width') ? wide : false,
      media: query,
      addEventListener: () => undefined,
      removeEventListener: () => undefined,
    }) as unknown as MediaQueryList
  window.ResizeObserver = class {
    observe() {}
    unobserve() {}
    disconnect() {}
  }
})

// The panel's code arrives on its first opening; after that it is there at once. On a busy machine
// that takes longer than a query should wait.
beforeAll(async () => {
  await import('./panel')
  window.innerWidth = 1600
  useChat.setState({ open: true })
  show()
  await screen.findByRole('textbox', {}, { timeout: 20_000 })
  cleanup()
  resetChat()
}, 90_000)

beforeEach(() => {
  window.innerWidth = 1600
  wide = true
  documentsEnabled = true
  broken = false
  // An answer that never comes, unless a test says otherwise.
  api.ask.mockReturnValue(new Promise(() => undefined))
})

afterEach(() => {
  cleanup()
  resetChat()
  vi.resetAllMocks()
})

function show() {
  const client = new QueryClient()
  client.setQueryData(sessionQuery.queryKey, { org: { documentsEnabled } } as SessionOut)
  return render(
    <QueryClientProvider client={client}>
      <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
        <SidebarProvider>
          <AssistantLauncher />
          <Assistant />
        </SidebarProvider>
      </IntlProvider>
    </QueryClientProvider>,
  )
}

const SITE = { id: '0192f0c1-7b1a-7c3d-9e2f-5a6b7c8d9e0f', name: 'Pune Plant' }

const message = (over: Partial<ChatMessage>): ChatMessage => ({
  id: 'a1',
  role: 'assistant',
  parts: [],
  steps: [],
  status: 'done',
  error: '',
  unverified: [],
  ...over,
})

const QUESTION = message({ id: 'q1', role: 'user', parts: [{ type: 'text', text: 'How much?' }] })

function showAnswer(over: Partial<ChatMessage>) {
  useChat.setState({ open: true, conversationId: 'c1', messages: [QUESTION, message(over)] })
  show()
}

const box = () => screen.getByRole('textbox', { name: 'Your question' })
const type = (text: string) => fireEvent.change(box(), { target: { value: text } })

describe('the panel', () => {
  it('opens from the top bar, takes the cursor and gives it back on closing', () => {
    show()
    const launcher = screen.getByRole('button', { name: 'Assistant' })
    expect(launcher).toHaveAttribute('aria-expanded', 'false')
    expect(screen.queryByRole('textbox')).not.toBeInTheDocument()
    fireEvent.click(launcher)
    expect(launcher).toHaveAttribute('aria-expanded', 'true')
    expect(box()).toHaveFocus()
    fireEvent.click(screen.getByRole('button', { name: 'Close the assistant' }))
    expect(launcher).toHaveFocus()
    expect(launcher).toHaveAttribute('aria-expanded', 'false')
  })

  it('keeps a fault of its own away from the page', () => {
    vi.spyOn(console, 'error').mockImplementation(() => undefined)
    api.list.mockImplementation(() => {
      throw new Error('broken')
    })
    useChat.setState({ open: true })
    show()
    fireEvent.click(screen.getByRole('button', { name: 'Conversations' }))
    expect(screen.getByRole('button', { name: 'Assistant' })).toBeInTheDocument()
    expect(screen.getByRole('alert')).toHaveTextContent('Something went wrong. Try again.')
    fireEvent.click(screen.getByRole('button', { name: 'New conversation' }))
    expect(box()).toBeInTheDocument()
  })

  it('is a sheet over the whole screen on a phone', () => {
    window.innerWidth = 390
    useChat.setState({ open: true })
    show()
    expect(screen.getByRole('dialog', { name: 'Assistant' })).toBeInTheDocument()
  })

  it('forgets the conversation when the organization’s pages are left', () => {
    showAnswer({ parts: [{ type: 'text', text: 'Private' }] })
    cleanup()
    expect(useChat.getState()).toMatchObject({ messages: [], open: false })
  })
})

describe('asking', () => {
  beforeEach(() => {
    useChat.setState({ open: true })
    show()
  })

  it('sends a suggestion with the open page', () => {
    fireEvent.click(screen.getByRole('button', { name: 'What counts as Scope 2?' }))
    expect(api.ask).toHaveBeenCalledWith(
      expect.objectContaining({
        text: 'What counts as Scope 2?',
        context: { page: 'intensity' },
      }),
    )
    expect(screen.getByText('Thinking', { selector: 'p:not([role])' })).toBeInTheDocument()
  })

  it('sends on Enter, not on Shift+Enter nor on the Enter that ends a composed word', () => {
    type('How much?')
    fireEvent.keyDown(box(), { key: 'Enter', shiftKey: true })
    fireEvent.keyDown(box(), { key: 'Enter', isComposing: true })
    fireEvent.keyDown(box(), { key: 'Enter', keyCode: 229 })
    expect(api.ask).not.toHaveBeenCalled()
    fireEvent.keyDown(box(), { key: 'Enter' })
    expect(api.ask).toHaveBeenCalledTimes(1)
    expect(box()).toHaveValue('')
    expect(screen.getByRole('button', { name: 'Stop the answer' })).toBeInTheDocument()
  })

  it('never sends the next question with the click that stops an answer', async () => {
    type('How much?')
    fireEvent.click(screen.getByRole('button', { name: 'Send' }))
    type('And then?')
    // A browser submits a form after the click's own handler, when the button already says Send.
    expect(screen.getByRole('button', { name: 'Stop the answer' })).toHaveAttribute(
      'type',
      'button',
    )
    fireEvent.click(screen.getByRole('button', { name: 'Stop the answer' }))
    await waitFor(() => expect(api.ask).toHaveBeenCalledTimes(1))
    expect(box()).toHaveValue('And then?')
  })

  it('leaves the cursor where the person put it when the answer comes', () => {
    type('How much?')
    fireEvent.click(screen.getByRole('button', { name: 'Send' }))
    const elsewhere = screen.getByRole('button', { name: 'Assistant' })
    elsewhere.focus()
    act(() => useChat.setState({ conversationId: 'c1' }))
    expect(elsewhere).toHaveFocus()
  })

  it('says how much to shorten a question that is too long', () => {
    type('x'.repeat(4_001))
    fireEvent.keyDown(box(), { key: 'Enter' })
    expect(api.ask).not.toHaveBeenCalled()
    expect(screen.getByRole('alert')).toHaveTextContent('4,000 characters. It has 4,001.')
  })

  it('says why a question was refused and keeps its words', async () => {
    api.ask.mockRejectedValue(new TypeError('offline'))
    type('How much?')
    fireEvent.click(screen.getByRole('button', { name: 'Send' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('could not be sent. Try again.')
    expect(box()).toHaveValue('How much?')
  })
})

describe('an answer', () => {
  it('says what it is looking up until words come', () => {
    showAnswer({ status: 'running', steps: [{ tool: 'get_emissions', state: 'running' }] })
    expect(screen.getByText('Adding up emissions')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Copy the answer' })).not.toBeInTheDocument()
  })

  it('points out figures that no lookup holds', () => {
    showAnswer({ parts: [{ type: 'text', text: 'About 12.5' }], unverified: ['12.5'] })
    expect(
      screen.getByText('Not found in your data: 12.5. Check this figure before using it.'),
    ).toBeInTheDocument()
  })

  it.each([
    ['declined', /can't answer this/],
    ['daily_limit', /Try again tomorrow/],
    ['a_new_one', /Something went wrong/],
  ])('says what to do after %s', (error, words) => {
    showAnswer({ status: 'failed', error })
    expect(screen.getByText(words)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }))
    expect(api.ask).toHaveBeenCalledWith(
      expect.objectContaining({ text: 'How much?', replaces: 'q1' }),
    )
  })

  it('lets the last question be changed', () => {
    showAnswer({ parts: [{ type: 'text', text: 'A lot' }] })
    fireEvent.click(screen.getByRole('button', { name: 'Change your question' }))
    expect(box()).toHaveValue('How much?')
    expect(box()).toHaveFocus()
    type('How much in May?')
    fireEvent.click(screen.getByRole('button', { name: 'Send' }))
    expect(api.ask).toHaveBeenCalledWith(
      expect.objectContaining({ text: 'How much in May?', replaces: 'q1' }),
    )
  })

  it('links to a page by its name, and to nothing it does not know', () => {
    showAnswer({
      parts: [
        { type: 'link', page: 'dashboard', site: SITE, start: '2025-04', end: '2026-03' },
        { type: 'link', page: 'https://evil.example' },
      ],
    })
    expect(screen.getAllByRole('link')).toHaveLength(1)
    expect(screen.getByRole('link', { name: 'Dashboard, Pune Plant' })).toHaveAttribute(
      'href',
      `/ghg-emission/dashboard/${SITE.id}?year=2025-26`,
    )
  })
})

describe('adding bills and spreadsheets', () => {
  const ADD = 'Add bills or a spreadsheet'
  const HERE = 'Drop bills or a spreadsheet'
  const OFFER = { type: 'link' as const, page: 'add-data' }
  const bill = new File(['%PDF'], 'march.pdf', { type: 'application/pdf' })
  const files = { dataTransfer: { types: ['Files'], files: [bill] } }

  const adding = () => screen.findByRole('dialog', { name: 'Add data' })
  const shut = () => act(() => useAddData.setState({ open: false }))

  it('starts from the button beside the question', async () => {
    showAnswer({ parts: [{ type: 'text', text: 'Hello' }] })
    fireEvent.click(screen.getByRole('button', { name: ADD }))
    expect(await adding()).toBeInTheDocument()
  })

  it('is the first thing to start with, and asks nothing', async () => {
    useChat.setState({ open: true })
    show()
    const [first] = within(screen.getByRole('list')).getAllByRole('button')
    expect(first).toHaveTextContent(ADD)
    fireEvent.click(first)
    expect(await adding()).toBeInTheDocument()
    expect(api.ask).not.toHaveBeenCalled()
  })

  it('starts from an answer that offers it', async () => {
    showAnswer({ parts: [OFFER] })
    const thread = screen.getByRole('region', { name: 'Conversation' })
    fireEvent.click(within(thread).getByRole('button', { name: ADD }))
    expect(await adding()).toBeInTheDocument()
  })

  it('takes files dropped anywhere on the panel', async () => {
    useChat.setState({ open: true })
    show()
    fireEvent.dragEnter(box(), files)
    // A browser opens the file itself unless the page says that it takes it.
    expect(fireEvent.dragOver(box(), files)).toBe(false)
    expect(fireEvent.drop(box(), files)).toBe(false)
    expect(await adding()).toHaveTextContent('march.pdf')
    expect(screen.queryByText(HERE)).not.toBeInTheDocument()
  })

  it('says where to drop for as long as files are over the panel', () => {
    useChat.setState({ open: true })
    show()
    const send = screen.getByRole('button', { name: 'Send' })
    fireEvent.dragEnter(box(), files)
    expect(screen.getByText(HERE)).toBeInTheDocument()
    // The next element is entered before the last one is left.
    fireEvent.dragEnter(send, files)
    fireEvent.dragLeave(box(), files)
    expect(screen.getByText(HERE)).toBeInTheDocument()
    fireEvent.dragLeave(send, files)
    expect(screen.queryByText(HERE)).not.toBeInTheDocument()
  })

  it('leaves dragged words to the question', () => {
    useChat.setState({ open: true })
    show()
    const words = { dataTransfer: { types: ['text/plain'], files: [] } }
    fireEvent.dragEnter(box(), words)
    expect(screen.queryByText(HERE)).not.toBeInTheDocument()
    expect(fireEvent.dragOver(box(), words)).toBe(true)
    expect(fireEvent.drop(box(), words)).toBe(true)
    expect(useAddData.getState().open).toBe(false)
  })

  it('keeps what the window holds while it is closed', async () => {
    useChat.setState({ open: true })
    show()
    act(() => openAddData())
    await adding()
    fireEvent.change(screen.getByLabelText('Note'), { target: { value: 'half done' } })
    shut()
    await waitFor(() => expect(screen.queryByLabelText('Note')).not.toBeInTheDocument())
    act(() => openAddData())
    expect(await screen.findByLabelText('Note')).toHaveValue('half done')
  })

  it('takes the panel’s place on a phone', async () => {
    window.innerWidth = 390
    useChat.setState({ open: true })
    show()
    fireEvent.click(within(screen.getByRole('list')).getByRole('button', { name: ADD }))
    const dialog = await adding()
    await waitFor(() =>
      expect(screen.queryByRole('dialog', { name: 'Assistant' })).not.toBeInTheDocument(),
    )
    expect(useChat.getState().open).toBe(false)
    await waitFor(() => expect(dialog).toContainElement(document.activeElement as HTMLElement))
  })

  it('keeps a fault in the window away from the panel, and opens again', async () => {
    vi.spyOn(console, 'error').mockImplementation(() => undefined)
    broken = true
    useChat.setState({ open: true })
    show()
    act(() => openAddData([bill]))
    await waitFor(() =>
      expect(toast.error).toHaveBeenCalledExactlyOnceWith('Something went wrong. Try again.'),
    )
    expect(useAddData.getState()).toMatchObject({ open: false, waiting: [] })
    expect(box()).toBeInTheDocument()
    broken = false
    act(() => openAddData())
    expect(await adding()).toBeInTheDocument()
  })

  it('forgets its files when the organization’s pages are left', () => {
    show()
    act(() => openAddData([bill]))
    cleanup()
    expect(useAddData.getState()).toMatchObject({ open: false, waiting: [] })
  })

  it('is nowhere while the organization may not send documents', () => {
    documentsEnabled = false
    showAnswer({ parts: [{ type: 'text', text: 'Hello' }, OFFER] })
    act(() => openAddData())
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: ADD })).not.toBeInTheDocument()
    fireEvent.dragEnter(box(), files)
    expect(screen.queryByText(HERE)).not.toBeInTheDocument()
    act(() => startNew())
    expect(within(screen.getByRole('list')).getAllByRole('button')).toHaveLength(4)
  })
})

describe('what a lookup found', () => {
  const base = {
    start: '2025-01',
    end: '2025-12',
    sites: [],
    siteCount: 2,
    at: '2026-12-24T09:00:00Z',
  }
  const values = {
    scope1: '10',
    scope2: '20',
    scope3Defra: '5',
    scope3Protocol: '700',
    totalDefra: '35',
    totalProtocol: '730',
  }
  const emissions = (over: Partial<EmissionsResult>): EmissionsResult => ({
    ...base,
    kind: 'emissions',
    groupBy: 'site',
    approvedOnly: true,
    measures: Object.keys(values),
    rows: [{ key: SITE.id, label: SITE.name, values }],
    total: { key: '', label: '', values },
    ...over,
  })
  const showResult = (
    result: EmissionsResult | EntriesResult | GapsResult,
    view: 'table' | 'chart' = 'table',
  ) => showAnswer({ parts: [{ type: 'result', view, result }] })

  it('names its period, sites, unit, approval rule and time', () => {
    showResult(emissions({}))
    const card = screen.getByRole('region', { name: 'Emissions by site' })
    expect(card).toHaveTextContent(/Jan\s–\sDec 2025, all 2 sites, tCO₂e/)
    expect(card).toHaveTextContent('Approved entries only. As of Dec 24, 2026')
  })

  it('shows one Scope 3 method at a time', () => {
    showResult(emissions({}))
    const card = screen.getByRole('region', { name: 'Emissions by site' })
    expect(card).toHaveTextContent('35.00')
    expect(card).not.toHaveTextContent('730.00')
    fireEvent.click(within(card).getByRole('button', { name: 'GHG Protocol' }))
    expect(card).toHaveTextContent('730.00')
    expect(card).not.toHaveTextContent('35.00')
  })

  it('draws a chart that can be read as a table', () => {
    showResult(emissions({ groupBy: 'month', rows: [{ key: '2025-01', values }] }), 'chart')
    expect(screen.getByRole('img', { name: 'Emissions by month' })).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Table' }))
    expect(screen.getByRole('row', { name: /Jan 2025 10.00 20.00 5.00 35.00/ })).toBeInTheDocument()
  })

  it('puts a comparison beside its figures', () => {
    const total = {
      key: '',
      values,
      previous: { ...values, scope1: '8' },
      percent: { scope1: '25.00', scope2: '0.00' },
    }
    showResult(
      emissions({
        groupBy: 'none',
        rows: [],
        total,
        compareStart: '2024-01',
        compareEnd: '2024-12',
      }),
    )
    expect(screen.getByRole('row', { name: 'Scope 1 10.00 8.00 +25.0%' })).toBeInTheDocument()
    expect(screen.getByRole('region', { name: 'Emissions' })).toHaveTextContent(/against Jan/)
  })

  it('opens a long list in place', () => {
    const rows = Array.from({ length: 30 }, (_, n) => ({
      key: `s${n}`,
      label: `Site ${n}`,
      values,
    }))
    showResult(emissions({ rows }))
    expect(screen.queryByText('Site 29')).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Show all 30' }))
    expect(screen.getByText('Site 29')).toBeInTheDocument()
  })

  it('lists entries with their answers and the page that holds them', async () => {
    showResult({
      ...base,
      kind: 'entries',
      questionCodes: [],
      order: 'largest',
      count: 40,
      rows: [
        {
          id: 'e1',
          site: SITE,
          questionCode: 'Q4',
          month: '2025-04',
          emission: '1234.5',
          approvalStatus: 'review',
          answers: [{ label: 'Units used', value: '1,500 kWh' }],
          factor: '0.82',
          factorUnit: 'kg CO2e/kWh',
          factorSource: 'CEA',
          hasFile: false,
        },
      ],
    })
    const row = screen.getByRole('button', { name: /Purchased Electricity/ })
    expect(row).toHaveTextContent('1,234.50')
    expect(row).toHaveTextContent('Under Review')
    fireEvent.click(row)
    expect(await screen.findByText('1,500 kWh')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Open the entry' })).toHaveAttribute(
      'href',
      `/ghg-emission/${SITE.id}/scope-2/purchased-electricity?month=4&year=2025`,
    )
  })

  it('opens a category entry on the methodology that holds it', async () => {
    showResult({
      ...base,
      kind: 'entries',
      questionCodes: [],
      order: 'newest',
      count: 1,
      rows: [
        {
          id: 'e1',
          site: SITE,
          questionCode: 'C1',
          methodology: 'spend_based_method',
          month: '2025-04',
          emission: '7',
          approvalStatus: null,
          answers: [],
          factor: null,
          factorUnit: '',
          factorSource: '',
          hasFile: false,
        },
      ],
    })
    fireEvent.click(screen.getByRole('button', { name: /Purchased Goods/i }))
    expect(await screen.findByRole('link', { name: 'Open the entry' })).toHaveAttribute(
      'href',
      `/ghg-emission/${SITE.id}/scope-3/purchased-goods-services/spend-based-method?month=4&year=2025`,
    )
  })

  it('opens the page a missing month belongs to', () => {
    showResult({
      ...base,
      kind: 'gaps',
      rows: [{ site: SITE, questionCode: 'Q1', missing: ['2025-03'], filled: 11 }],
      more: 0,
      complete: 4,
    })
    expect(
      screen.getByRole('link', { name: 'Add Mar 2025 for Stationary Combustion, Pune Plant' }),
    ).toHaveAttribute(
      'href',
      `/ghg-emission/${SITE.id}/scope-1/stationary-combustion?month=3&year=2025`,
    )
  })

  it.each([
    [
      emissions({ rows: [], total: { key: '', values: { scope1: '0' } } }),
      'No emissions in this period',
    ],
    [
      { ...base, kind: 'entries', questionCodes: [], order: 'newest', count: 0, rows: [] },
      'No entries in this period',
    ],
    [{ ...base, kind: 'gaps', rows: [], more: 0, complete: 3 }, 'No months are missing'],
  ] as const)('says when there is nothing (%#)', (result, words) => {
    showResult(result as EmissionsResult | EntriesResult | GapsResult)
    expect(screen.getByText(words)).toBeInTheDocument()
  })
})

describe('earlier conversations', () => {
  const items = [{ id: 'c1', title: 'Total for 2025', updatedAt: '2026-12-24T09:00:00Z' }]

  it('lists them and opens one', async () => {
    api.list.mockReturnValue({ data: { items } })
    api.open.mockResolvedValue({ id: 'c1', title: '', messages: [] })
    useChat.setState({ open: true, listing: true })
    show()
    fireEvent.click(screen.getByRole('button', { name: /^Total for 2025/ }))
    await waitFor(() => expect(api.open).toHaveBeenCalledWith('c1'))
    expect(box()).toBeInTheDocument()
  })

  it('asks before deleting, and clears the thread when it was open', async () => {
    api.list.mockReturnValue({ data: { items } })
    api.remove.mockResolvedValue({})
    useChat.setState({ open: true, listing: true, conversationId: 'c1', messages: [QUESTION] })
    show()
    fireEvent.click(screen.getByRole('button', { name: 'Delete Total for 2025' }))
    expect(api.remove).not.toHaveBeenCalled()
    await act(async () => {
      fireEvent.click(await screen.findByRole('button', { name: 'Delete' }))
    })
    expect(api.remove).toHaveBeenCalledWith({ data: { id: 'c1' } })
    expect(useChat.getState()).toMatchObject({ conversationId: null, messages: [], listing: true })
  })

  it('says when there are none', () => {
    api.list.mockReturnValue({ data: { items: [] } })
    useChat.setState({ open: true, listing: true })
    show()
    expect(screen.getByText('Your conversations will be listed here')).toBeInTheDocument()
  })
})

import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { type ReactNode, useState } from 'react'
import { toast } from 'sonner'
import { IntlProvider } from 'use-intl'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import type { AccessRow, ChangeRow } from '@/api/generated/model'
import type { ApprovalsSearch } from '@/lib/approvals/requests'
import { messagesFor } from '@/lib/messages'

import { ApprovalsDesk } from './desk'

vi.mock('@tanstack/react-router', () => ({
  Link: ({ children }: { children?: ReactNode }) => <a href="/">{children}</a>,
  useNavigate: () => vi.fn(),
}))
vi.mock('sonner', () => ({ toast: { success: vi.fn(), error: vi.fn(), warning: vi.fn() } }))
vi.mock('@/hooks/use-wide', () => ({ useIsWide: () => true }))
vi.mock('./request-details', () => ({ RequestDetails: () => null, RequestStatus: () => null }))
vi.mock('@/components/admin/recent-activity', () => ({ RecentActivity: () => null }))
vi.mock('@/lib/session', () => ({
  useSession: () => ({ staff: { role: 'super_admin', grants: [] } }),
}))

const change = {
  id: 'cr1',
  changeType: 'users.create',
  createdAt: '2026-12-20T10:00:00Z',
  decidedAt: null,
  deciderName: null,
  decisionNote: '',
  lastError: '',
  orgId: null,
  orgName: null,
  requesterId: 'u1',
  requesterName: 'Teo Marchetti',
  requesterRole: 'admin',
  status: 'pending',
  summary: 'Add user Ana Reyes',
  targetId: null,
  targetType: 'users',
} as ChangeRow
const access = {
  id: 'ac1',
  createdAt: '2026-12-19T10:00:00Z',
  decidedAt: null,
  deciderName: null,
  decisionNote: '',
  expiresAt: null,
  grantedHours: null,
  orgId: 'o1',
  orgName: 'Kestrel Foods',
  reason: 'Fix a site',
  requestedHours: 4,
  requesterId: 'u1',
  requesterName: 'Teo Marchetti',
  requesterRole: 'admin',
  state: 'pending',
  updatedAt: '2026-12-19T10:00:00Z',
} as AccessRow

const older = { ...access, id: 'ac2', orgName: 'Orbit Labs', createdAt: '2026-12-18T10:00:00Z' }
const newer = {
  ...change,
  id: 'cr2',
  summary: 'Add user Li Wei',
  createdAt: '2026-12-21T10:00:00Z',
}

const fetchMock = vi.fn<typeof fetch>()
const onSearch = vi.fn<(next: ApprovalsSearch, options?: { replace?: boolean }) => void>()
const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': status < 400 ? 'application/json' : 'application/problem+json' },
  })
const problem = (status: number, detail: string) =>
  json({ type: 'about:blank', title: 'Refused', status, detail }, status)

function serve({
  lists = 200,
  changes = [change],
  accesses = [access],
  decide = () => json({ result: {} }),
}: {
  lists?: number
  changes?: ChangeRow[]
  accesses?: AccessRow[]
  decide?: () => Response | Promise<Response>
} = {}) {
  fetchMock.mockImplementation((input) => {
    const { pathname } = new URL(input as string, 'http://x')
    if (pathname.includes('decide')) return Promise.resolve(decide())
    if (pathname.endsWith('/pending_counts'))
      return Promise.resolve(json({ changes: 1, access: 1 }))
    if (lists !== 200) return Promise.resolve(problem(lists, 'Try later'))
    if (pathname.endsWith('/approvals/changes')) return Promise.resolve(json({ requests: changes }))
    if (pathname.endsWith('/approvals/access')) return Promise.resolve(json({ requests: accesses }))
    return Promise.resolve(json({}))
  })
}

const decisions = () =>
  fetchMock.mock.calls
    .filter(([url]) => (url as string).includes('decide'))
    .map(([url, init]) => [
      new URL(url as string, 'http://x').pathname.split('/').at(-1),
      JSON.parse(init?.body as string) as object,
    ])

/** Holds the search the way the page's address does. */
function Page({ start }: { start: ApprovalsSearch }) {
  const [search, setSearch] = useState(start)
  return (
    <ApprovalsDesk
      search={search}
      onSearch={(next, options) => {
        onSearch(next, options)
        setSearch(next)
      }}
    />
  )
}

async function show(search: ApprovalsSearch = {}) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const { unmount } = render(
    <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
      <QueryClientProvider client={client}>
        <Page start={search} />
      </QueryClientProvider>
    </IntlProvider>,
  )
  await act(() => Promise.resolve())
  return { unmount, refetch: () => act(() => client.invalidateQueries()) }
}

const title = () => screen.findByRole('heading', { level: 2 })

beforeEach(() => {
  document.cookie = 'csrftoken=abc'
  vi.stubGlobal('fetch', fetchMock)
  serve()
})
afterEach(() => {
  cleanup()
  fetchMock.mockReset()
  vi.unstubAllGlobals()
  vi.clearAllMocks()
})

describe('ApprovalsDesk', () => {
  it('lists changes and edit access together and opens the newest', async () => {
    await show()
    expect(await screen.findByRole('heading', { level: 2 })).toHaveTextContent('Ana Reyes')
    expect(screen.getByText('1 of 2')).toBeInTheDocument()
    expect(screen.getByText(/Kestrel Foods/)).toBeInTheDocument()
  })

  it('asks for a note before it rejects, and sends nothing until then', async () => {
    await show()
    fireEvent.click(await screen.findByRole('button', { name: 'Reject' }))
    expect(screen.getByRole('alert')).toBeInTheDocument()
    expect(screen.getByLabelText('Note')).toHaveFocus()
    expect(decisions()).toEqual([])
    fireEvent.change(screen.getByLabelText('Note'), { target: { value: 'Wrong company' } })
    fireEvent.click(screen.getByRole('button', { name: 'Reject' }))
    await waitFor(() => expect(toast.success).toHaveBeenCalled())
    expect(decisions()).toEqual([
      ['decide_change', { id: 'cr1', decision: 'reject', note: 'Wrong company' }],
    ])
  })

  it('opens the next request after a decision', async () => {
    await show()
    fireEvent.click(await screen.findByRole('button', { name: 'Approve' }))
    await waitFor(() => expect(onSearch).toHaveBeenCalledWith({ id: 'ac1' }, { replace: true }))
  })

  it('stays on a request that could not be approved', async () => {
    serve({ decide: () => problem(409, 'The user exists already') })
    await show()
    fireEvent.click(await screen.findByRole('button', { name: 'Approve' }))
    await waitFor(() => expect(toast.error).toHaveBeenCalledWith('The user exists already'))
    expect(await title()).toHaveTextContent('Ana Reyes')
  })

  it('keeps the open request, and its note, when a newer one arrives', async () => {
    const { refetch } = await show()
    fireEvent.change(await screen.findByLabelText('Note'), { target: { value: 'Wrong company' } })
    serve({ changes: [newer, change] })
    await refetch()
    expect(await screen.findByText('2 of 3')).toBeInTheDocument()
    expect(await title()).toHaveTextContent('Ana Reyes')
    expect(screen.getByLabelText('Note')).toHaveValue('Wrong company')
  })

  it('leaves the reader where they went while the decision was being saved', async () => {
    let answer: (response: Response) => void = () => undefined
    serve({
      accesses: [access, older],
      decide: () => new Promise<Response>((resolve) => (answer = resolve)),
    })
    await show()
    fireEvent.click(await screen.findByRole('button', { name: 'Approve' }))
    await waitFor(() => expect(decisions()).toHaveLength(1))
    fireEvent.click(screen.getByRole('button', { name: 'Next' }))
    fireEvent.click(screen.getByRole('button', { name: 'Next' }))
    expect(screen.getByText('3 of 3')).toBeInTheDocument()
    await act(() => {
      answer(json({ result: {} }))
      return Promise.resolve()
    })
    await waitFor(() => expect(toast.success).toHaveBeenCalled())
    expect(onSearch).toHaveBeenLastCalledWith({ id: 'ac2' }, { replace: true })
  })

  it('does not call the reader back to the page they left', async () => {
    let answer: (response: Response) => void = () => undefined
    serve({ decide: () => new Promise<Response>((resolve) => (answer = resolve)) })
    const { unmount } = await show()
    fireEvent.click(await screen.findByRole('button', { name: 'Approve' }))
    await waitFor(() => expect(decisions()).toHaveLength(1))
    unmount()
    onSearch.mockClear()
    answer(json({ result: {} }))
    await waitFor(() => expect(toast.success).toHaveBeenCalled())
    expect(onSearch).not.toHaveBeenCalled()
  })

  it('says nothing waits once the last request is decided', async () => {
    serve({
      accesses: [],
      decide: () => {
        serve({ changes: [], accesses: [] })
        return json({ result: {} })
      },
    })
    await show()
    fireEvent.click(await screen.findByRole('button', { name: 'Approve' }))
    expect(await screen.findByText('Nothing waits for a decision')).toBeInTheDocument()
    expect(onSearch).toHaveBeenLastCalledWith({ id: undefined }, { replace: true })
  })

  it('gives edit access for the hours that were asked for', async () => {
    await show({ id: 'ac1' })
    fireEvent.click(await screen.findByRole('button', { name: 'Approve' }))
    await waitFor(() => expect(decisions()).toHaveLength(1))
    expect(decisions()[0]).toEqual(['decide_access', { id: 'ac1', decision: 'approve', hours: 4 }])
  })

  it('steps through the requests with J and K from anywhere on the page', async () => {
    await show()
    expect(await screen.findByText('1 of 2')).toBeInTheDocument()
    fireEvent.keyDown(document.body, { key: 'j' })
    expect(await screen.findByText('2 of 2')).toBeInTheDocument()
    fireEvent.keyDown(document.body, { key: 'k' })
    expect(await screen.findByText('1 of 2')).toBeInTheDocument()
  })

  it('leaves J and K alone while typing or picking from a list', async () => {
    await show()
    fireEvent.keyDown(await screen.findByLabelText('Note'), { key: 'j' })
    const filter = screen.getByRole('combobox', { name: 'Type' })
    fireEvent.keyDown(filter, { key: 'j' })
    fireEvent.click(filter)
    fireEvent.keyDown(await screen.findByRole('option', { name: 'All types' }), { key: 'j' })
    expect(screen.getByText('1 of 2')).toBeInTheDocument()
  })

  it('says why the requests are missing and reads them again', async () => {
    serve({ lists: 500 })
    await show()
    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('Try later')
    serve()
    fireEvent.click(within(alert.parentElement as HTMLElement).getByRole('button'))
    expect(await screen.findByRole('heading', { level: 2 })).toHaveTextContent('Ana Reyes')
  })
})

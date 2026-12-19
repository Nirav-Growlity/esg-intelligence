import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import type { ReactNode } from 'react'
import { toast } from 'sonner'
import { IntlProvider } from 'use-intl'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import type { ActionRow } from '@/api/generated/model'
import { messagesFor } from '@/lib/messages'
import { agentReturn } from '@/routes/login'

import { AgentQueue } from './agent-queue'

vi.mock('sonner', () => ({ toast: { success: vi.fn(), error: vi.fn() } }))

function wrap(children: ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return (
    <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    </IntlProvider>
  )
}

function action(overrides: Partial<ActionRow> = {}): ActionRow {
  return {
    id: '0193c0de-0000-7000-8000-000000000001',
    agentName: 'Claude',
    batchId: null,
    createdAt: '2026-12-01T10:00:00Z',
    decidedAt: null,
    error: null,
    expiresAt: '2026-12-08T10:00:00Z',
    input: { siteId: 's1', formPayload: { quantity: 12, unit: 'litres', rows: [{ a: 1 }] } },
    mine: true,
    month: 4,
    onBehalfOf: 'Asha Rao',
    operation: 'ghg.create_entry',
    preview: { entries: [{ emission: '1.5' }, { emission: '2.25' }] },
    questionCode: 'Q2',
    siteId: 's1',
    siteName: 'Pune plant',
    status: 'pending',
    summary: 'Q2 for Apr 2025',
    year: 2025,
    ...overrides,
  }
}

const json = (body: unknown, status = 200) =>
  Promise.resolve(
    new Response(JSON.stringify(body), {
      status,
      headers: { 'Content-Type': 'application/json' },
    }),
  )

const fetchMock = vi.fn<typeof fetch>()
const urlOf = (input: Parameters<typeof fetch>[0]) =>
  input instanceof Request ? input.url : input.toString()

function serve(items: ActionRow[], enabled = true) {
  fetchMock.mockImplementation((input, init) => {
    const url = urlOf(input)
    if (url.includes('/agents/actions')) return json({ items, enabled })
    if (url.includes('/agents/confirm') || url.includes('/agents/reject')) {
      const { ids } = JSON.parse(init?.body as string) as { ids: string[] }
      const done = url.includes('confirm') ? 'confirmed' : 'rejected'
      return json({
        dryRun: false,
        result: {
          outcomes: ids.map((id, i) => ({ id, status: i === 1 ? 'failed' : done })),
        },
      })
    }
    if (url.includes('/agents/edit')) return json({ dryRun: false, result: items[0] })
    return json({}, 404)
  })
}

function rowOf(cell: HTMLElement) {
  const row = cell.closest('tr')
  if (!row) throw new Error('not in a table row')
  return row
}

function sent(path: string) {
  const call = fetchMock.mock.calls.find(([input]) => urlOf(input).includes(path))
  return call ? (JSON.parse(call[1]?.body as string) as Record<string, unknown>) : undefined
}

beforeEach(() => {
  vi.stubGlobal('fetch', fetchMock)
  document.cookie = 'csrftoken=abc'
})

afterEach(() => {
  cleanup()
  fetchMock.mockReset()
  vi.unstubAllGlobals()
  vi.clearAllMocks()
})

describe('AgentQueue', () => {
  it('lists a proposal with its period, previewed emission, agent and person', async () => {
    serve([action()])
    render(wrap(<AgentQueue status="pending" onStatus={vi.fn()} />))
    const row = rowOf(await screen.findByText('New entry'))
    expect(within(row).getByText('Q2, Pune plant')).toBeInTheDocument()
    expect(within(row).getByText('Apr 2025')).toBeInTheDocument()
    expect(within(row).getByText('3.75')).toBeInTheDocument()
    expect(within(row).getByText('Claude')).toBeInTheDocument()
    expect(within(row).getByText('Asha Rao')).toBeInTheDocument()
  })

  it('confirms one proposal', async () => {
    serve([action()])
    render(wrap(<AgentQueue status="pending" onStatus={vi.fn()} />))
    fireEvent.click(await screen.findByRole('button', { name: 'Confirm' }))
    await waitFor(() => expect(toast.success).toHaveBeenCalledWith('1 proposal confirmed'))
    expect(sent('/agents/confirm')).toEqual({ ids: [action().id] })
  })

  it("confirms only the selected proposals that are the person's own, and reports a failure", async () => {
    const mine = [action({ id: 'a1' }), action({ id: 'a2', summary: 'Q4' })]
    serve([...mine, action({ id: 'b1', mine: false, summary: 'Q9' })])
    render(wrap(<AgentQueue status="pending" onStatus={vi.fn()} />))
    await screen.findByRole('checkbox', { name: 'Select Q9' })
    fireEvent.click(screen.getByRole('checkbox', { name: 'Select all' }))
    fireEvent.click(screen.getByRole('button', { name: 'Confirm 2 proposals' }))
    await waitFor(() => expect(toast.error).toHaveBeenCalledWith('1 proposal could not be saved'))
    expect(toast.success).toHaveBeenCalledWith('1 proposal confirmed')
    expect(sent('/agents/confirm')).toEqual({ ids: ['a1', 'a2'] })
  })

  it("doesn't offer confirm or edit on someone else's proposal", async () => {
    serve([action({ mine: false })])
    render(wrap(<AgentQueue status="pending" onStatus={vi.fn()} />))
    expect(await screen.findByRole('button', { name: 'Reject' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Confirm' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Edit' })).not.toBeInTheDocument()
  })

  it('edits the plain values and sends nested ones back unchanged', async () => {
    serve([action()])
    render(wrap(<AgentQueue status="pending" onStatus={vi.fn()} />))
    fireEvent.click(await screen.findByRole('button', { name: 'Edit' }))
    // The dialog sits in the browser's top layer (popover), which jsdom treats as hidden.
    fireEvent.change(screen.getByLabelText('quantity'), { target: { value: '15' } })
    expect(screen.queryByLabelText('rows')).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Save', hidden: true }))
    await waitFor(() => expect(toast.success).toHaveBeenCalledWith('Proposal updated'))
    expect(sent('/agents/edit')).toEqual({
      id: action().id,
      input: { siteId: 's1', formPayload: { quantity: 15, unit: 'litres', rows: [{ a: 1 }] } },
    })
  })

  it('says when outside agents are off and nothing is listed', async () => {
    serve([], false)
    render(wrap(<AgentQueue status="pending" onStatus={vi.fn()} />))
    expect(
      await screen.findByText('Outside agents are off for your organization.'),
    ).toBeInTheDocument()
  })

  it('shows why a proposal failed', async () => {
    serve([
      action({ status: 'failed', error: { detail: 'The entry changed after the proposal.' } }),
    ])
    render(wrap(<AgentQueue status="failed" onStatus={vi.fn()} />))
    const row = rowOf(await screen.findByText('The entry changed after the proposal.'))
    expect(within(row).getByText('Failed')).toBeInTheDocument()
  })
})

describe('agentReturn', () => {
  it('returns only to the authorize step', () => {
    expect(agentReturn('/identity/o/authorize?client_id=x')).toBe(
      '/identity/o/authorize?client_id=x',
    )
    for (const next of [
      '/',
      '//evil.example',
      'https://evil.example/identity/o/authorize?',
      '/identity/o/token',
      7,
    ])
      expect(agentReturn(next)).toBeNull()
  })
})

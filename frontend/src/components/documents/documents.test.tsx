import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import type { ReactNode } from 'react'
import { IntlProvider } from 'use-intl'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import type { DocumentLineRow, DocumentOut } from '@/api/generated/model'
import { messagesFor } from '@/lib/messages'

import { DocumentReview } from './document-review'

vi.mock('sonner', () => ({ toast: { success: vi.fn(), error: vi.fn() } }))
vi.mock('@tanstack/react-router', () => ({
  Link: ({ children }: { children: ReactNode }) => <a href="/documents">{children}</a>,
}))

function line(overrides: Partial<DocumentLineRow> = {}): DocumentLineRow {
  return {
    id: 'l1',
    state: 'ready',
    problem: '',
    errors: {},
    read: {
      description: 'Electricity',
      periodStart: '2026-10-01',
      periodEnd: '2026-10-31',
      quantity: '1482',
      unit: 'kWh',
      amount: '',
      currency: '',
    },
    siteId: 's1',
    siteName: 'Leeds Warehouse',
    year: 2026,
    month: 10,
    questionCode: 'Q4',
    formPayload: { consumption: 1482 },
    values: [{ id: 'consumption', label: 'Consumption', value: '1482' }],
    actionId: 'a1',
    preview: { entries: [{ emission: '0.2623' }] },
    actionError: null,
    ...overrides,
  }
}

const TWO_MONTHS = line({
  id: 'l2',
  state: 'open',
  problem: 'period',
  actionId: null,
  preview: null,
  month: null,
  year: null,
  questionCode: 'Q1',
  read: { ...line().read, periodStart: '2026-09-14', periodEnd: '2026-10-13' },
})

function bill(overrides: Partial<DocumentOut> = {}): DocumentOut {
  return {
    id: 'd1',
    fileName: 'October.pdf',
    contentType: 'application/pdf',
    fileUrl: 'https://files.example/1',
    status: 'ready',
    error: '',
    supplier: 'Northfield Energy',
    invoiceNumber: 'NE-1',
    sentBy: 'Asha Rao',
    mine: true,
    repeated: false,
    repeatName: null,
    createdAt: '2026-11-01T10:00:00Z',
    open: 1,
    ready: 1,
    confirmed: 0,
    dismissed: 0,
    lines: [line(), TWO_MONTHS],
    ...overrides,
  }
}

const fetchMock = vi.fn<typeof fetch>()
const urlOf = (input: Parameters<typeof fetch>[0]) =>
  input instanceof Request ? input.url : input.toString()

function show(document: DocumentOut) {
  fetchMock.mockImplementation((input) => {
    const url = urlOf(input)
    const body = url.includes('/documents/document/')
      ? document
      : url.includes('/confirm')
        ? { dryRun: false, result: { outcomes: [{ id: 'a1', status: 'confirmed' }] } }
        : url.includes('/sites/list')
          ? { items: [] }
          : { dryRun: false, result: { id: 'l2', actionId: 'a2', outcomes: [] } }
    return Promise.resolve(
      new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json' } }),
    )
  })
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
      <QueryClientProvider client={client}>
        <DocumentReview documentId="d1" />
      </QueryClientProvider>
    </IntlProvider>,
  )
}

const sent = (path: string) => {
  const call = fetchMock.mock.calls.find(([input]) => urlOf(input).includes(path))
  return call ? (JSON.parse(call[1]?.body as string) as Record<string, unknown>) : undefined
}

beforeEach(() => {
  fetchMock.mockReset()
  vi.stubGlobal('fetch', fetchMock)
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('DocumentReview', () => {
  it('confirms only the lines that are ready', async () => {
    show(bill())

    fireEvent.click(await screen.findByRole('button', { name: 'Confirm 1 entry' }))

    await waitFor(() => expect(sent('/agents/confirm')).toEqual({ ids: ['a1'] }))
  })

  it('offers the months a bill spans and sends the one picked', async () => {
    show(bill())
    const item = (await screen.findByText('Needs a month')).closest('li') as HTMLElement
    expect(within(item).getByText('This period covers more than one month.')).toBeTruthy()

    fireEvent.click(within(item).getByRole('combobox', { name: 'Month' }))
    const options = await screen.findAllByRole('option')
    expect(options.map((o) => o.textContent)).toEqual(['September 2026', 'October 2026'])
    fireEvent.click(options[0])

    await waitFor(() =>
      expect(sent('/documents/complete_line')).toEqual({
        lineId: 'l2',
        siteId: 's1',
        year: 2026,
        month: 9,
      }),
    )
  })

  it('gives someone else no way to change or confirm it', async () => {
    show(bill({ mine: false }))
    await screen.findByText('Needs a month')

    expect(screen.queryByRole('button', { name: /Confirm|Edit|Reject/ })).toBeNull()
    expect(screen.queryByRole('combobox')).toBeNull()
  })

  it('says why a file was not read', async () => {
    show(bill({ status: 'failed', error: 'too_long', lines: [] }))

    expect(
      await screen.findByText('This file is too long to read. Split it and add the parts.'),
    ).toBeTruthy()
  })
})

import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen } from '@testing-library/react'
import type { ReactNode } from 'react'
import { IntlProvider } from 'use-intl'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import type { ChangeRow, OrgRow } from '@/api/generated/model'
import { messagesFor } from '@/lib/messages'

import { EndingPlans, WaitingRequests } from './dashboard-attention'

vi.mock('@tanstack/react-router', () => ({
  Link: ({
    to,
    params,
    search,
    children,
  }: {
    to: string
    params?: { orgId: string }
    search?: { id: string }
    children?: ReactNode
  }) => (
    <a href={to.replace('$orgId', params?.orgId ?? '') + (search ? `?id=${search.id}` : '')}>
      {children}
    </a>
  ),
}))

vi.mock('@/lib/session', () => ({
  useSession: () => ({ staff: { role: 'super_admin', grants: ['organizations.view'] } }),
}))

const DAY = 86_400_000
const inDays = (days: number) => new Date(Date.now() + days * DAY).toISOString()
const org = (id: string, companyName: string, days: number) =>
  ({ id, companyName, expiryDate: inDays(days), logoUrl: null }) as OrgRow
const change = (id: string, summary: string) =>
  ({
    id,
    changeType: 'users.create',
    createdAt: inDays(-1),
    orgId: null,
    orgName: null,
    requesterName: 'Teo Marchetti',
    requesterRole: 'admin',
    status: 'pending',
    summary,
    targetType: 'users',
  }) as ChangeRow

const fetchMock = vi.fn<typeof fetch>()
const json = (body: unknown) =>
  new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json' } })

function serve({ orgs = [] as OrgRow[], changes = [] as ChangeRow[] }) {
  fetchMock.mockImplementation((input) => {
    const url = input as string
    if (url.includes('/approvals/changes')) return Promise.resolve(json({ requests: changes }))
    if (url.includes('/approvals/access')) return Promise.resolve(json({ requests: [] }))
    return Promise.resolve(json({ items: orgs, total: orgs.length }))
  })
}

function show(children: ReactNode) {
  render(
    <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
      <QueryClientProvider
        client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
      >
        {children}
      </QueryClientProvider>
    </IntlProvider>,
  )
}

beforeEach(() => {
  vi.stubGlobal('fetch', fetchMock)
})
afterEach(() => {
  cleanup()
  fetchMock.mockReset()
  vi.unstubAllGlobals()
})

describe('what needs someone on the dashboard', () => {
  it('opens each waiting request in Approvals', async () => {
    serve({ changes: [change('cr1', 'Add user Ana Reyes')] })
    show(<WaitingRequests />)
    expect(await screen.findByRole('link', { name: /Ana Reyes/ })).toHaveAttribute(
      'href',
      '/admin/approvals?id=cr1',
    )
  })

  it('leads to the plan of each customer whose plan ends soon, the soonest first', async () => {
    serve({
      orgs: [
        org('o1', 'Kestrel Foods', 300),
        org('o2', 'Aurelia Ceramics', 40),
        org('o3', 'Tallgrass', 10),
      ],
    })
    show(<EndingPlans />)
    await screen.findByText('Tallgrass')
    expect(screen.getAllByRole('link').map((link) => link.getAttribute('href'))).toEqual([
      '/admin/organization/o3/plan',
      '/admin/organization/o2/plan',
    ])
  })

  it('says so when nothing waits', async () => {
    serve({})
    show(<WaitingRequests />)
    expect(await screen.findByText('Nothing waits for a decision')).toBeInTheDocument()
  })
})

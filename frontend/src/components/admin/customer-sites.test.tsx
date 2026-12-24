import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { IntlProvider } from 'use-intl'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import type { SiteRow } from '@/api/generated/model'
import { messagesFor } from '@/lib/messages'

import { CustomerSites } from './customer-sites'

let grants: string[]

vi.mock('@/lib/session', () => ({ useSession: () => ({ staff: { role: 'admin', grants } }) }))

const site = (id: string, name: string, status: string) =>
  ({ id, name, status, siteCode: id, type: '', address: '', city: '', country: '' }) as SiteRow

const fetchMock = vi.fn<typeof fetch>()

/** The row of a site, once the list is in. */
async function row(name: string) {
  return within(await screen.findByRole('row', { name: new RegExp(name) }))
}

function show(...held: string[]) {
  grants = ['organizations.view', ...held]
  render(
    <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
      <QueryClientProvider
        client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
      >
        <CustomerSites orgId="o1" />
      </QueryClientProvider>
    </IntlProvider>,
  )
}

beforeEach(() => {
  vi.stubGlobal('fetch', fetchMock)
  fetchMock.mockImplementation((input) =>
    Promise.resolve(
      new Response(
        JSON.stringify(
          (input as string).includes('/sites/org/')
            ? {
                companyName: 'Kestrel Foods',
                orgCode: 'KES',
                liveCount: 1,
                siteLimit: 5,
                items: [site('S1', 'Aveiro mill', 'live'), site('S2', 'Porto depot', 'locked')],
              }
            : (input as string).includes('waiting')
              ? { targetIds: [] }
              : [],
        ),
        { headers: { 'Content-Type': 'application/json' } },
      ),
    ),
  )
})
afterEach(() => {
  cleanup()
  fetchMock.mockReset()
  vi.unstubAllGlobals()
})

describe('the sites of a customer', () => {
  it('says who unlocks a locked site to staff who can not', async () => {
    show('organizations.delete')
    const locked = await row('Porto depot')
    expect(locked.getByText('Contact Growlity to unlock')).toBeInTheDocument()
    expect(locked.queryByRole('button')).toBeNull()
    fireEvent.click((await row('Aveiro mill')).getByRole('button'))
    expect(await screen.findByRole('menuitem', { name: 'Delete' })).toBeInTheDocument()
    expect(screen.queryByRole('menuitem', { name: 'Lock' })).toBeNull()
  })

  it('says it to staff who may only look, and gives them no actions', async () => {
    show()
    expect((await row('Porto depot')).getByText('Contact Growlity to unlock')).toBeInTheDocument()
    expect((await row('Aveiro mill')).queryByRole('button')).toBeNull()
  })

  it('unlocks a locked site before it can be edited', async () => {
    show('organizations.update')
    const locked = await row('Porto depot')
    expect(locked.queryByText('Contact Growlity to unlock')).toBeNull()
    fireEvent.click(locked.getByRole('button'))
    expect(await screen.findByRole('menuitem', { name: 'Unlock' })).toBeInTheDocument()
    expect(screen.queryByRole('menuitem', { name: 'Edit' })).toBeNull()
  })
})

import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { type ReactNode, Suspense } from 'react'
import { IntlProvider } from 'use-intl'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { TooltipProvider } from '@/components/ui/tooltip'
import { messagesFor } from '@/lib/messages'

import { OrganizationSettings } from './organization'
import { SitesUsers } from './sites-users'

vi.mock('sonner', () => ({ toast: { info: vi.fn(), error: vi.fn(), success: vi.fn() } }))

const SESSION = {
  org: { id: 'o1', companyName: 'Demo Industries', orgCode: 'DEMO', measurementYear: '' },
  user: { id: 'u1', name: 'Demo Admin', email: 'demo@example.com', role: 'org_admin' },
}
const ORG = {
  id: 'o1',
  companyName: 'Demo Industries',
  website: 'https://demo.example',
  about: '',
  address: '1 Demo Road',
  country: '',
  state: '',
  city: 'Vadodara',
  zipCode: '',
  sector: '',
  subSector: '',
  industry: '',
  employee: '',
  orgCode: 'DEMO',
  expiryDate: '2027-12-31',
  measurementYear: 'Calendar Year',
  scope3Selection: 'defra',
  canEdit: true,
  canReplaceLogo: false,
  logoUrl: null,
}
const site = (id: string, name: string) => ({
  id,
  name,
  siteCode: id,
  type: 'Factory',
  status: 'live',
})
const SITES = [site('s1', 'Demo Plant'), site('s2', 'North Depot'), site('s3', 'City Office')]

let assigned: string[]
let live: typeof SITES
let posts: { path: string; body: unknown }[]

function reply(path: string, init?: RequestInit): [number, unknown] {
  if (init?.method === 'POST') {
    const { body } = init
    posts.push({
      path,
      body: JSON.parse((body instanceof FormData ? body.get('payload') : body) as string),
    })
    if (path === '/orgs/update') {
      return [
        422,
        { title: 'x', status: 422, errors: [{ field: 'employee', message: 'Required' }] },
      ]
    }
    return [200, {}]
  }
  if (path === '/accounts/session') return [200, SESSION]
  if (path.startsWith('/orgs/')) return [200, ORG]
  if (path.startsWith('/geo/')) return [200, []]
  if (path === '/sites/list') {
    return [200, { items: live, liveCount: 3, siteLimit: null, canEdit: true }]
  }
  const user = { name: 'Leo Marin', email: 'leo@example.com', role: 'manager', status: 'active' }
  return [
    200,
    {
      items: [
        { ...user, id: 'u2', isActive: false, sites: SITES.filter((s) => assigned.includes(s.id)) },
      ],
      usersCount: 1,
      userLimit: null,
    },
  ]
}

beforeEach(() => {
  assigned = ['s1']
  live = SITES
  posts = []
  document.cookie = 'csrftoken=x'
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string, init?: RequestInit) => {
      const [status, body] = reply(url.replace('/api/v1', '').replace(/\?.*/, ''), init)
      const type = status < 400 ? 'application/json' : 'application/problem+json'
      return Promise.resolve(
        new Response(JSON.stringify(body), { status, headers: { 'Content-Type': type } }),
      )
    }),
  )
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

const show = (screenUnderTest: ReactNode) => {
  const client = new QueryClient()
  render(
    <QueryClientProvider client={client}>
      <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
        <TooltipProvider>
          <Suspense>{screenUnderTest}</Suspense>
        </TooltipProvider>
      </IntlProvider>
    </QueryClientProvider>,
  )
  return client
}

describe('Settings', () => {
  it('opens the group of a refused field, keeping what was typed', async () => {
    show(<OrganizationSettings />)
    fireEvent.click(await screen.findByRole('button', { name: 'Edit: Address' }))
    fireEvent.change(screen.getByLabelText('City'), { target: { value: 'Surat' } })
    expect(screen.getByRole('button', { name: 'Edit: Company' })).toBeDisabled()
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    expect(await screen.findByLabelText('Employees')).toHaveFocus()
    expect(screen.getByLabelText('City')).toHaveValue('Surat')
    // The fields nobody edits here still go along, as today.
    expect(posts.at(-1)?.body).toMatchObject({
      city: 'Surat',
      companyName: 'Demo Industries',
      measurementYear: 'Calendar Year',
      scope3Selection: 'defra',
      expiryDate: '2027-12-31',
    })
  })

  it("changes one site on the person's list as the server holds it now", async () => {
    show(<SitesUsers />)
    const remove = await screen.findByRole('button', { name: 'Remove: Leo Marin' })
    // Someone else adds a site after this list was read.
    assigned = ['s1', 's3']
    fireEvent.click(remove)
    await waitFor(() =>
      expect(posts).toEqual([
        { path: '/org_users/update', body: { id: 'u2', isActive: false, siteIds: ['s3'] } },
      ]),
    )
  })

  it('never moves an open delete dialog on to another site', async () => {
    const client = show(<SitesUsers />)
    fireEvent.click(await screen.findByRole('button', { name: 'Delete: Demo Plant' }))
    live = SITES.slice(1)
    await client.invalidateQueries()
    await waitFor(() =>
      expect(screen.queryByRole('button', { name: /^Demo Plant/, hidden: true })).toBeNull(),
    )
    const dialog = screen.getByRole('alertdialog')
    expect(within(dialog).getByText('Demo Plant')).toBeVisible()
    expect(within(dialog).queryByText('North Depot')).toBeNull()
  })
})

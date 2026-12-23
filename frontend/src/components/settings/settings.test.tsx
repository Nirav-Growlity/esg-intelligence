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
  classification: {
    sector: 'Manufacturing',
    subSector: '2029_other_chemical',
    industry: '',
    locked: false,
  },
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

const SECTORS = [
  {
    name: 'Manufacturing',
    legacy: false,
    subSectors: [
      { name: 'Manufacture of textiles', industries: [{ code: '131', name: 'Weaving' }] },
      { name: 'Manufacture of paper', industries: [{ code: '1701', name: 'Pulp' }] },
    ],
  },
  {
    name: 'Construction',
    legacy: false,
    subSectors: [{ name: 'Civil engineering', industries: [] }],
  },
  { name: 'Non-classified', legacy: true, subSectors: [] },
]

let org: typeof ORG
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
  if (path === '/orgs/classifications') return [200, SECTORS]
  if (path.startsWith('/orgs/')) return [200, org]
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
  org = ORG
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
  const field = (name: string) => screen.getByRole('combobox', { name })
  const pick = async (name: string, option: string) => {
    fireEvent.click(field(name))
    const choice = await screen.findByRole('option', { name: option })
    // A plain select picks on the release that follows a press inside its list.
    fireEvent.pointerDown(choice)
    fireEvent.click(choice)
    await waitFor(() => expect(field(name)).toHaveTextContent(option))
  }

  it('narrows sub sector and industry, and empties them when the one above changes', async () => {
    show(<OrganizationSettings />)
    fireEvent.click(await screen.findByRole('button', { name: 'Edit: Business' }))
    await waitFor(() => expect(field('Sector')).toHaveTextContent('Manufacturing'))
    // An older value no list has is not shown as a choice.
    await waitFor(() => expect(field('Sub Sector')).toHaveTextContent('Select Sub Sector'))
    expect(field('Industry')).toBeDisabled()

    await pick('Sub Sector', 'Manufacture of textiles')
    await pick('Industry', 'Weaving')
    await pick('Sub Sector', 'Manufacture of paper')
    expect(field('Industry')).toHaveTextContent('Select Industry')
    await pick('Industry', 'Pulp')
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(posts).toHaveLength(1))
    expect(posts[0].body).toMatchObject({
      sector: 'Manufacturing',
      subSector: 'Manufacture of paper',
      industry: 'Pulp',
    })
  })

  it('shows an older sector by name without offering it', async () => {
    org = { ...ORG, classification: { ...ORG.classification, sector: 'Non-classified' } }
    show(<OrganizationSettings />)
    fireEvent.click(await screen.findByRole('button', { name: 'Edit: Business' }))
    await waitFor(() => expect(field('Sector')).toHaveTextContent('Non-classified'))
    // Open to focus, so a refused sub sector is where the cursor goes.
    await waitFor(() => expect(field('Sub Sector')).toBeEnabled())
    fireEvent.click(field('Sector'))
    expect(await screen.findByRole('option', { name: 'Construction' })).toBeInTheDocument()
    expect(screen.queryByRole('option', { name: 'Non-classified' })).toBeNull()
  })

  it('saves again once a refused size is picked', async () => {
    show(<OrganizationSettings />)
    fireEvent.click(await screen.findByRole('button', { name: 'Edit: Business' }))
    await pick('Sector', 'Construction')
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(field('Employees')).toHaveFocus())
    await pick('Employees', '101–500')
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(posts).toHaveLength(2))
    expect(posts[1].body).toMatchObject({ employee: '101_500_employee' })
  })

  it('leaves only the size open once the organization follows the ISIC list', async () => {
    org = {
      ...ORG,
      industry: 'Pulp',
      employee: '500+_employee',
      classification: {
        sector: 'Manufacturing',
        subSector: 'Manufacture of paper',
        industry: 'Pulp',
        locked: true,
      },
    }
    show(<OrganizationSettings />)
    expect(await screen.findByText('500+')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Edit: Business' }))
    await waitFor(() => expect(field('Industry')).toHaveTextContent('Pulp'))
    for (const name of ['Sector', 'Sub Sector', 'Industry']) expect(field(name)).toBeDisabled()
    expect(field('Employees')).toBeEnabled()
  })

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

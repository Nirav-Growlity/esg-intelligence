import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { toast } from 'sonner'
import { IntlProvider } from 'use-intl'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import type { OrgDetail } from '@/api/generated/model'
import { messagesFor } from '@/lib/messages'

import { CustomerEditorProvider } from './customer-editor'
import { OrgBlockSection } from './org-block'

interface Blocking {
  shouldBlockFn: (move: { next: { pathname: string } }) => boolean
}

let role: string
let blocks: Blocking['shouldBlockFn']

vi.mock('@tanstack/react-router', () => ({
  useBlocker: ({ shouldBlockFn }: Blocking) => {
    blocks = shouldBlockFn
    return { status: 'idle' }
  },
  useNavigate: () => vi.fn(),
  useRouterState: () => '/admin/organization/o1/details',
}))
vi.mock('sonner', () => ({ toast: { success: vi.fn(), error: vi.fn() } }))
vi.mock('@/lib/session', () => ({
  useSession: () => ({ staff: { role, grants: ['organizations.view', 'organizations.update'] } }),
}))

const ORG: OrgDetail = {
  id: 'o1',
  orgCode: 'AUR',
  companyName: 'Aurelia Ceramics',
  website: 'https://aurelia.example.com',
  classification: { sector: 'Manufacturing', subSector: 'Ceramics', industry: 'Tiles' },
  sector: 'Manufacturing',
  subSector: 'Ceramics',
  industry: 'Tiles',
  employee: '51-200',
  about: '',
  address: '12 Kiln Road',
  country: 'PT',
  state: '',
  city: 'Aveiro',
  zipCode: '3800',
  subscription: 'pro',
  expiryDate: '2027-06-30T00:00:00Z',
  siteLimit: 5,
  userLimit: null,
  measurementYear: 'Calendar Year',
  scope3Selection: 'both',
  makerCheckerEnabled: false,
  logoUrl: null,
  canEdit: true,
  canReplaceLogo: true,
} as OrgDetail

const fetchMock = vi.fn<typeof fetch>()
const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': status < 400 ? 'application/json' : 'application/problem+json' },
  })

const sent = () =>
  fetchMock.mock.calls
    .filter(([url]) => (url as string).includes('/orgs/update'))
    .map(([, init]) => JSON.parse((init?.body as FormData).get('payload') as string) as object)

function serve({
  update = () => json({ result: {} }),
  waiting = [] as string[],
  matrix = () => json({ catalog: [], states: {} }),
} = {}) {
  fetchMock.mockImplementation((input) => {
    const url = input as string
    if (url.includes('/orgs/update')) return Promise.resolve(update())
    if (url.includes('waiting')) return Promise.resolve(json({ targetIds: waiting }))
    if (url.includes('feature-matrix')) return Promise.resolve(matrix())
    return Promise.resolve(json([]))
  })
}

async function show(org = ORG) {
  render(
    <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
      <QueryClientProvider
        client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
      >
        <CustomerEditorProvider org={org}>
          <OrgBlockSection block="company" />
          <OrgBlockSection block="address" />
        </CustomerEditorProvider>
      </QueryClientProvider>
    </IntlProvider>,
  )
  await act(() => Promise.resolve())
}

const bar = () => screen.getByRole('region', { name: 'Unsaved changes' })
const edit = (block: string) => {
  fireEvent.click(screen.getByRole('button', { name: `Edit ${block}` }))
}
const type = (label: string, value: string) => {
  fireEvent.change(screen.getByLabelText(new RegExp(`^${label}`)), { target: { value } })
}

beforeEach(() => {
  role = 'super_admin'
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

describe('editing a customer in place', () => {
  it('reads first, then counts what was changed across blocks', async () => {
    await show()
    expect(screen.queryByRole('textbox')).toBeNull()
    edit('Company')
    edit('Address')
    type('City', 'Porto')
    type('Company Name', 'Aurelia Group')
    expect(bar()).toHaveTextContent('2 unsaved changes')
    type('City', 'Aveiro')
    expect(bar()).toHaveTextContent('1 unsaved change')
  })

  it('saves the whole organization and goes back to reading', async () => {
    await show()
    edit('Address')
    type('City', 'Porto')
    fireEvent.click(within(bar()).getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(screen.queryByRole('textbox')).toBeNull())
    expect(sent()).toHaveLength(1)
    expect(sent()[0]).toMatchObject({
      orgCode: 'AUR',
      companyName: 'Aurelia Ceramics',
      city: 'Porto',
      siteLimit: 5,
      userLimit: null,
    })
    expect(toast.success).toHaveBeenCalledWith('Organization updated successfully')
  })

  it('undoes one change from the review', async () => {
    await show()
    edit('Company')
    edit('Address')
    type('City', 'Porto')
    type('Company Name', 'Aurelia Group')
    fireEvent.click(within(bar()).getByRole('button', { name: 'Review' }))
    const review = await screen.findByRole('dialog')
    expect(within(review).getByRole('row', { name: /City/ })).toHaveTextContent('AveiroPorto')
    fireEvent.click(within(review).getByRole('button', { name: /Undo.*City/ }))
    expect(within(review).queryByRole('row', { name: /City/ })).toBeNull()
    expect(within(review).getByRole('row', { name: /Aurelia Group/ })).toBeInTheDocument()
  })

  it('shows a refused field where it is, with the reason', async () => {
    serve({
      update: () =>
        json(
          {
            type: 'about:blank',
            title: 'Unprocessable',
            status: 422,
            errors: [{ field: 'zipCode', message: 'Enter a valid Zip Code' }],
          },
          422,
        ),
    })
    await show()
    edit('Address')
    type('Zip Code', 'x')
    fireEvent.click(within(bar()).getByRole('button', { name: 'Save' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Enter a valid Zip Code')
    expect(screen.getByLabelText(/^Zip Code/)).toHaveFocus()
    expect(bar()).toHaveTextContent('1 unsaved change')
  })

  it('says a change goes to a Super Admin before and after it is sent', async () => {
    role = 'admin'
    serve({
      update: () =>
        json(
          { changeRequestId: 'c1', detail: 'Sent to Super Admin', dryRun: false, pending: true },
          202,
        ),
    })
    await show()
    edit('Address')
    type('City', 'Porto')
    fireEvent.click(within(bar()).getByRole('button', { name: 'Send for approval' }))
    await waitFor(() => expect(toast.success).toHaveBeenCalledWith('Sent to Super Admin'))
  })

  it('takes no edit while a held change waits', async () => {
    role = 'admin'
    serve({ waiting: ['o1'] })
    await show()
    await waitFor(() => expect(screen.queryByRole('button', { name: /^Edit/ })).toBeNull())
    expect(screen.getAllByText('Waiting for approval')).toHaveLength(2)
  })

  it('sends a custom plan only with its feature access, and reads that again', async () => {
    serve({ matrix: () => json({ type: 'about:blank', title: 'Down', status: 500 }, 500) })
    await show({ ...ORG, subscription: 'custom' })
    edit('Address')
    type('City', 'Porto')
    const retry = await within(bar()).findByRole('button', { name: 'Try again' })
    expect(within(bar()).getByRole('alert')).toBeInTheDocument()
    expect(within(bar()).getByRole('button', { name: 'Save' })).toBeDisabled()
    serve({ matrix: () => json({ catalog: [], states: { reports: 'locked' } }) })
    fireEvent.click(retry)
    await waitFor(() => expect(within(bar()).getByRole('button', { name: 'Save' })).toBeEnabled())
    fireEvent.click(within(bar()).getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(sent()).toHaveLength(1))
    expect(sent()[0]).toMatchObject({ city: 'Porto', featureAccess: { reports: 'locked' } })
  })

  it('asks before the changes are lost, not between the sections of the customer', async () => {
    await show()
    edit('Address')
    const leaves = (pathname: string) => blocks({ next: { pathname } })
    expect(leaves('/admin/user')).toBe(false)
    type('City', 'Porto')
    expect(leaves('/admin/user')).toBe(true)
    expect(leaves('/admin/organization/o2')).toBe(true)
    expect(leaves('/admin/organization/o1/plan')).toBe(false)
  })
})

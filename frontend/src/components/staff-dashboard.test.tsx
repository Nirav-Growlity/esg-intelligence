import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { toast } from 'sonner'
import { IntlProvider } from 'use-intl'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import type { LoginPage, StaffDashboard as Landing } from '@/api/generated/model'
import { messagesFor } from '@/lib/messages'
import type { StaffSearch } from '@/lib/staff-dashboard'

import { StaffDashboard } from './staff-dashboard'

// Neither list of its own here: what needs someone has a test of its own.
vi.mock('@/lib/session', () => ({ useSession: () => ({ staff: { role: 'admin', grants: [] } }) }))
vi.mock('sonner', () => ({ toast: { error: vi.fn() } }))

const writeFile = vi.fn()
vi.mock('xlsx', () => ({
  utils: {
    aoa_to_sheet: (rows: string[][]) => ({ rows }),
    book_new: () => ({ sheets: {} as Record<string, unknown> }),
    book_append_sheet: (
      book: { sheets: Record<string, unknown> },
      sheet: unknown,
      name: string,
    ) => {
      book.sheets[name] = sheet
    },
  },
  writeFile: (...args: unknown[]) => {
    writeFile(...args)
  },
}))

const fetchMock = vi.fn<typeof fetch>()

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: {
      'Content-Type': status < 400 ? 'application/json' : 'application/problem+json',
    },
  })

const LANDING: Landing = {
  organizations: 1234,
  sites: 2,
  users: 3,
  ghgDefra: '12.345',
  ghgProtocol: '-15',
  recentOrganizations: [],
  recentSites: [],
  recentUsers: [
    {
      id: 'u1',
      createdAt: '2026-12-01T00:00:00Z',
      companyName: 'Acme',
      name: 'Ana',
      email: 'ana@example.com',
      isActive: false,
    },
  ],
}

const LOGINS: LoginPage = {
  items: [
    {
      id: 'l1',
      createdAt: '2026-12-02T09:00:00Z',
      userName: 'Ben',
      email: 'ben@example.com',
      userDeleted: true,
      ipAddress: '0.0.0.0',
      browser: 'Chrome',
    },
  ],
  page: 1,
  pageSize: 10,
  total: 1,
  totalPages: 1,
}

const SEARCH: StaffSearch = { page: 1, pageSize: 10, from: '2026-12-01', to: '2026-12-17' }

function respond(all: () => Response = () => json({ items: LOGINS.items })) {
  fetchMock.mockImplementation((input) => {
    const url = new URL(input as string, 'http://x')
    if (url.pathname.endsWith('/logins/all')) return Promise.resolve(all())
    if (url.pathname.endsWith('/logins')) return Promise.resolve(json(LOGINS))
    return Promise.resolve(json(LANDING))
  })
}

function show(onSearch = vi.fn(), search = SEARCH) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
      <QueryClientProvider client={client}>
        <StaffDashboard search={search} onSearch={onSearch} />
      </QueryClientProvider>
    </IntlProvider>,
  )
  return onSearch
}

function requested(path: string): URL[] {
  return fetchMock.mock.calls
    .map(([input]) => new URL(input as string, 'http://x'))
    .filter((url) => url.pathname === path)
}

beforeEach(() => {
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => {
  cleanup()
  fetchMock.mockReset()
  vi.unstubAllGlobals()
  vi.clearAllMocks()
})

describe('StaffDashboard', () => {
  it('shows the counts and switches the GHG total to the protocol', async () => {
    respond()
    show()

    expect(await screen.findByText('1,234')).toBeTruthy()
    expect(screen.getByText('12.35')).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: 'GHG Protocol' }))

    expect(screen.getByText('-15.00')).toBeTruthy()
  })

  it("reads the login page for the URL's range and shows today's words", async () => {
    respond()
    show()

    expect(await screen.findByText('Ben (Deleted)')).toBeTruthy()
    expect(screen.getByText('Not detected')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Users' }))
    expect(screen.getByText('False')).toBeTruthy()
    const [logins] = requested('/api/v1/dashboard/staff/logins')
    expect(Object.fromEntries(logins.searchParams)).toEqual({
      from: '2026-12-01',
      to: '2026-12-17',
      page: '1',
      pageSize: '10',
    })
  })

  it('refuses a reversed range without navigating', async () => {
    respond()
    const onSearch = show()

    fireEvent.change(await screen.findByLabelText('From date'), {
      target: { value: '2026-12-10' },
    })
    fireEvent.change(screen.getByLabelText('To date'), { target: { value: '2026-12-01' } })
    fireEvent.click(screen.getByRole('button', { name: 'Apply' }))

    expect(screen.getByText('From date must be before or equal to To date.')).toBeTruthy()
    expect(onSearch).not.toHaveBeenCalled()
  })

  it('applies a range from page 1 and resets to the default month', async () => {
    respond()
    const onSearch = show(vi.fn(), { ...SEARCH, page: 3, pageSize: 25 })

    fireEvent.change(await screen.findByLabelText('From date'), {
      target: { value: '2026-11-01' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Apply' }))
    fireEvent.click(screen.getByRole('button', { name: 'Reset' }))

    expect(onSearch).toHaveBeenNthCalledWith(1, {
      page: 1,
      pageSize: 25,
      from: '2026-11-01',
      to: '2026-12-17',
    })
    expect(onSearch).toHaveBeenNthCalledWith(2, { page: 1, pageSize: 10 })
  })

  it('exports every login in the applied range', async () => {
    respond()
    show()
    await screen.findByText('Ben (Deleted)')

    const buttons = screen.getAllByRole('button', { name: 'Excel' })
    await act(async () => {
      fireEvent.click(buttons[buttons.length - 1])
      await new Promise((resolve) => setTimeout(resolve, 0))
    })

    await waitFor(() => expect(writeFile).toHaveBeenCalled())
    const [all] = requested('/api/v1/dashboard/staff/logins/all')
    expect(Object.fromEntries(all.searchParams)).toEqual({ from: '2026-12-01', to: '2026-12-17' })
    const [book, fileName] = writeFile.mock.calls[0] as [
      { sheets: Record<string, { rows: string[][] }> },
      string,
    ]
    expect(fileName).toBe('recent-login-activity.xlsx')
    expect(book.sheets['Login Activity'].rows).toEqual([
      ['Date', 'User Name', 'Email', 'IP Address', 'Browser'],
      ['Dec 2, 2026', 'Ben (Deleted)', 'ben@example.com', 'Not detected', 'Chrome'],
    ])
  })

  it('exports the newest records of the kind on screen', async () => {
    respond()
    show()
    await screen.findByText('1,234')

    fireEvent.click(screen.getByRole('button', { name: 'Users' }))
    fireEvent.click(screen.getAllByRole('button', { name: 'Excel' })[0])

    await waitFor(() => expect(writeFile).toHaveBeenCalled())
    const [book, fileName] = writeFile.mock.calls[0] as [
      { sheets: Record<string, { rows: string[][] }> },
      string,
    ]
    expect(fileName).toBe('latest-users-additions.xlsx')
    expect(book.sheets.Users.rows).toEqual([
      ['Date', 'Organization', 'Name', 'Email', 'Active'],
      ['Dec 1, 2026', 'Acme', 'Ana', 'ana@example.com', 'False'],
    ])
  })

  it('says so when the login export fails', async () => {
    respond(() => json({ detail: 'Unauthorized' }, 403))
    show()
    await screen.findByText('Ben (Deleted)')

    const buttons = screen.getAllByRole('button', { name: 'Excel' })
    await act(async () => {
      fireEvent.click(buttons[buttons.length - 1])
      await new Promise((resolve) => setTimeout(resolve, 0))
    })

    await waitFor(() =>
      expect(toast.error).toHaveBeenCalledWith('Unable to export login activity.'),
    )
    expect(writeFile).not.toHaveBeenCalled()
  })
})

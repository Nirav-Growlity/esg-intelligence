import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { toast } from 'sonner'
import { IntlProvider } from 'use-intl'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import type { SiteRow } from '@/api/generated/model'
import { LockSiteDialog } from '@/components/sites/site-actions'
import { messagesFor } from '@/lib/messages'

import { CountBadge } from './count-badge'
import { AccessStateBadge } from './status'

vi.mock('sonner', () => ({ toast: { success: vi.fn(), error: vi.fn() } }))

function wrap(children: ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return (
    <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    </IntlProvider>
  )
}

const fetchMock = vi.fn<typeof fetch>()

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

describe('CountBadge', () => {
  it('is hidden when nothing waits', () => {
    const { container } = render(wrap(<CountBadge count={0} />))
    expect(container).toBeEmptyDOMElement()
  })

  it('caps the number at 99+ and reads out the full count', () => {
    render(wrap(<CountBadge count={140} />))
    expect(screen.getByText('99+')).toHaveAccessibleName('140 waiting')
  })
})

describe('AccessStateBadge', () => {
  it('shows when an active grant ends', () => {
    render(
      wrap(<AccessStateBadge row={{ state: 'approved', expiresAt: '2026-12-16T14:30:00Z' }} />),
    )
    expect(screen.getByText(/^Active until .*30/)).toBeInTheDocument()
  })

  it('names a finished request', () => {
    render(wrap(<AccessStateBadge row={{ state: 'expired', expiresAt: '2026-12-16T14:30:00Z' }} />))
    expect(screen.getByText('Expired')).toBeInTheDocument()
  })
})

describe('a staff change held for a Super Admin (202)', () => {
  it("toasts the server's message instead of the saved message", async () => {
    fetchMock.mockImplementation((input) => {
      const url = input instanceof Request ? input.url : input.toString()
      if (url.includes('/lock')) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              changeRequestId: '0193c0de-0000-7000-8000-000000000001',
              detail: 'Sent to Super Admin for approval',
              dryRun: false,
              pending: true,
            }),
            { status: 202, headers: { 'Content-Type': 'application/json' } },
          ),
        )
      }
      return Promise.resolve(new Response('{}', { status: 200 }))
    })
    const onClose = vi.fn()
    const site = { id: 's1', name: 'Plant', status: 'active' } as SiteRow

    render(wrap(<LockSiteDialog site={site} orgId="o1" onClose={onClose} />))
    fireEvent.click(screen.getByRole('button', { name: 'Lock' }))

    await waitFor(() => expect(onClose).toHaveBeenCalled())
    expect(toast.success).toHaveBeenCalledWith('Sent to Super Admin for approval')
    expect(toast.error).not.toHaveBeenCalled()
  })
})

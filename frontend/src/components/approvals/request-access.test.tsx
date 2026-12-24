import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { IntlProvider } from 'use-intl'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import { messagesFor } from '@/lib/messages'

import { RequestAccessDialog } from './request-access'

beforeEach(() => {
  vi.stubGlobal(
    'fetch',
    vi.fn((input: string) =>
      Promise.resolve(
        new Response(JSON.stringify(input.includes('/orgs') ? { items: [] } : { requests: [] }), {
          headers: { 'Content-Type': 'application/json' },
        }),
      ),
    ),
  )
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

it('starts empty each time, not with the reason written for another organization', async () => {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const dialog = (open: boolean, orgId: string) => (
    <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
      <QueryClientProvider client={client}>
        <RequestAccessDialog open={open} onOpenChange={vi.fn()} orgId={orgId} />
      </QueryClientProvider>
    </IntlProvider>
  )
  const { rerender } = render(dialog(true, 'o1'))
  fireEvent.change(await screen.findByLabelText('Reason'), {
    target: { value: 'Correct the Q3 electricity entry' },
  })
  rerender(dialog(false, 'o1'))
  rerender(dialog(true, 'o2'))
  expect(await screen.findByLabelText('Reason')).toHaveValue('')
})

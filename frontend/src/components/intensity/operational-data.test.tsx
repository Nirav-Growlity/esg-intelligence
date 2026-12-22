import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { Suspense } from 'react'
import { IntlProvider } from 'use-intl'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import { messagesFor } from '@/lib/messages'

import { OperationalData } from './operational-data'

const METRIC = {
  id: 'm1',
  revenue: '100',
  turnover: '90',
  pppAdjustedRevenue: null,
  facilityAreaSqm: null,
  employeeCount: null,
  productionOutput: null,
  revenueCurrency: 'USD',
  productionUnit: 'MT',
}

beforeEach(() => {
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string) =>
      Promise.resolve(
        Response.json(
          url.includes('/accounts/session')
            ? { org: { id: 'o1', measurementYear: 'Calendar Year' }, user: { role: 'org_admin' } }
            : { metric: METRIC },
        ),
      ),
    ),
  )
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

const show = () =>
  render(
    <QueryClientProvider client={new QueryClient()}>
      <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
        <Suspense>
          <OperationalData />
        </Suspense>
      </IntlProvider>
    </QueryClientProvider>,
  )

it('keeps a typed figure until it is saved or cancelled', async () => {
  show()
  fireEvent.click(await screen.findByRole('button', { name: /^Turnover/ }))
  // Nothing typed yet: the other tiles still open.
  expect(screen.getByRole('button', { name: /^Revenue/ })).toBeEnabled()
  fireEvent.change(screen.getByLabelText(/^Turnover/), { target: { value: '95' } })
  expect(screen.getByRole('button', { name: /^Revenue/ })).toBeDisabled()
  fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))
  expect(screen.getByRole('button', { name: /^Revenue/ })).toBeEnabled()
})

it('keeps the tile open until its save lands', async () => {
  show()
  fireEvent.click(await screen.findByRole('button', { name: /^Turnover/ }))
  vi.stubGlobal(
    'fetch',
    vi.fn(() => new Promise(() => undefined)),
  )
  fireEvent.click(screen.getByRole('button', { name: 'Save' }))
  await waitFor(() => expect(screen.getByRole('button', { name: /^Revenue/ })).toBeDisabled())
  fireEvent.keyDown(screen.getByLabelText(/^Turnover/), { key: 'Escape' })
  expect(screen.getByLabelText(/^Turnover/)).toBeVisible()
})

it('shows another currency on every figure that shares it', async () => {
  show()
  fireEvent.click(await screen.findByRole('button', { name: /^Turnover/ }))
  fireEvent.click(screen.getByRole('combobox', { name: /^Currency/ }))
  const euro = await screen.findByRole('option', { name: 'EUR Mn' })
  // The list takes a click only from the pointer that went down on the option.
  fireEvent.pointerDown(euro)
  fireEvent.click(euro)
  expect(await screen.findByRole('button', { name: /^Revenue.*EUR Mn/ })).toBeDisabled()
})

import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { IntlProvider } from 'use-intl'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import type { LogRow } from '@/api/generated/model'
import { groupRows } from '@/lib/audit'
import { messagesFor } from '@/lib/messages'

import type { useLogs } from './api'
import { LogSplit } from './split'

let wide = true
vi.mock('@/hooks/use-wide', () => ({ useIsWide: () => wide }))

const row = (id: string) =>
  ({
    id,
    summary: `Change ${id}`,
    actorId: 'u1',
    actorName: 'Leo Marin',
    actorRole: 'manager',
    module: 'ghg',
    source: 'web',
    action: 'update',
    actionAt: '2026-12-01T10:00:00Z',
    requestId: '',
  }) as unknown as LogRow

const onPerson = vi.fn()
const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
const list = (rows: LogRow[], view = 'all', isPlaceholderData = false) => (
  <QueryClientProvider client={client}>
    <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
      <LogSplit
        view={view}
        logs={{ data: { rows }, isPlaceholderData } as unknown as ReturnType<typeof useLogs>}
        groups={groupRows(rows)}
        lastMayContinue={false}
        empty={null}
        onPerson={onPerson}
        onFilter={vi.fn()}
      />
    </IntlProvider>
  </QueryClientProvider>
)
const current = () =>
  screen.getAllByRole('button').find((item) => item.getAttribute('aria-current') === 'true')

beforeEach(() => {
  wide = true
  vi.stubGlobal(
    'fetch',
    vi.fn(() => new Promise(() => undefined)),
  )
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

it('stays on the change being read when newer ones arrive', () => {
  const { rerender } = render(list([row('2'), row('1')]))
  expect(current()).toHaveTextContent('Change 2')
  rerender(list([row('3'), row('2'), row('1')]))
  expect(current()).toHaveTextContent('Change 2')
  // Another filter or page starts on its own first change.
  rerender(list([row('9')], 'deletes'))
  expect(current()).toHaveTextContent('Change 9')
})

it('drops a change picked from the old list while the next view loads', () => {
  const { rerender } = render(list([row('2'), row('1')]))
  rerender(list([row('2'), row('1')], 'deletes', true))
  fireEvent.click(screen.getByRole('button', { name: /Change 1/ }))
  expect(current()).toHaveTextContent('Change 1')
  rerender(list([row('9')], 'deletes'))
  expect(current()).toHaveTextContent('Change 9')
})

it('opens the drawer only when a change is chosen, with the person in it', () => {
  wide = false
  render(list([row('1')]))
  expect(screen.queryByRole('dialog')).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: /Change 1/ }))
  expect(screen.getByRole('dialog')).toBeVisible()
  fireEvent.click(screen.getByRole('button', { name: /^Leo Marin/ }))
  expect(onPerson).toHaveBeenCalledWith(expect.objectContaining({ id: '1' }))
})

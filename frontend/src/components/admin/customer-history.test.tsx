import { cleanup, render, screen } from '@testing-library/react'
import { IntlProvider } from 'use-intl'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { messagesFor } from '@/lib/messages'

import { CustomerHistory } from './customer-history'

let grants: string[]

vi.mock('@/lib/session', () => ({ useSession: () => ({ staff: { role: 'admin', grants } }) }))
vi.mock('./customer-context', () => ({ useCustomer: () => ({ org: { id: 'o1' } }) }))
vi.mock('@/components/audit/explorer', () => ({
  AuditExplorer: ({ variant }: { variant: string }) => <p>{`log: ${variant}`}</p>,
}))

function show(log: 'admin' | undefined, ...held: string[]) {
  grants = held
  render(
    <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
      <CustomerHistory search={{ log }} onSearch={vi.fn()} />
    </IntlProvider>,
  )
}

afterEach(cleanup)

describe('the history of a customer', () => {
  it('opens the log the link names', () => {
    show('admin', 'audit_logs.view', 'admin_logs.view')
    expect(screen.getByText('log: admin')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Admin Logs', pressed: true })).toBeInTheDocument()
  })

  it('opens the log this person may read when the link names the other', () => {
    show('admin', 'audit_logs.view')
    expect(screen.getByText('log: growlity')).toBeInTheDocument()
    cleanup()
    show(undefined, 'admin_logs.view')
    expect(screen.getByText('log: admin')).toBeInTheDocument()
    expect(screen.queryByRole('button')).toBeNull()
  })
})

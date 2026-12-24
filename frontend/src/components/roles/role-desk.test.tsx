import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import type { ReactNode } from 'react'
import { toast } from 'sonner'
import { IntlProvider } from 'use-intl'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '@/api/fetcher'
import type { PlatformUserRow } from '@/api/generated/model'
import { messagesFor } from '@/lib/messages'

import { RoleDesk } from './role-desk'

interface Access {
  data: { userId: string; permissions: string[] }
}

const setPermissions = vi.fn<(input: Access) => Promise<object>>()
const refresh = vi.fn(() => Promise.resolve())
let people: PlatformUserRow[]
let role: string

vi.mock('@tanstack/react-router', () => ({
  Link: ({ children }: { children?: ReactNode }) => <a href="/">{children}</a>,
  useBlocker: () => ({ status: 'idle' }),
}))
vi.mock('sonner', () => ({ toast: { success: vi.fn(), error: vi.fn() } }))
vi.mock('@/hooks/use-wide', () => ({ useIsWide: () => true }))
vi.mock('@/lib/session', () => ({
  useSession: () => ({ staff: { role, grants: ['role_management.view'] } }),
}))
vi.mock('./use-refresh-staff', () => ({ useRefreshStaff: () => refresh }))
vi.mock('@/api/generated/accounts/accounts', () => ({
  useAccountsPlatformUsers: () => ({ data: people, isPending: false, isError: false }),
}))
vi.mock('@/api/generated/roles/roles', () => ({
  useRolesSetPermissions: () => ({ mutateAsync: setPermissions }),
}))

const person = (id: string, name: string, roleKey: string, permissions: string[]) =>
  ({
    id,
    name,
    email: `${id}@staff.example.com`,
    role: roleKey,
    permissions,
    status: 'active',
    isActive: true,
    orgId: null,
  }) as PlatformUserRow

function show(personId?: string) {
  render(
    <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
      <RoleDesk personId={personId} onPerson={vi.fn()} />
    </IntlProvider>,
  )
}

const box = (label: string) => screen.getByRole('checkbox', { name: label })
const bar = () => screen.getByRole('region', { name: 'Unsaved changes' })

beforeEach(() => {
  role = 'super_admin'
  people = [
    person('ines', 'Ines Calloway', 'super_admin', ['dashboard.view', 'users.view']),
    person('teo', 'Teo Marchetti', 'admin_user', ['dashboard.view']),
    person('suni', 'Sunniva Dahl', 'admin', ['dashboard.view', 'users.view']),
  ]
  setPermissions.mockResolvedValue({})
})
afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

describe('RoleDesk', () => {
  it('saves everyone whose access changed, each with their whole list', async () => {
    show()
    fireEvent.click(box('Users: View, Teo Marchetti'))
    fireEvent.click(box('Users: View, Sunniva Dahl'))
    expect(bar().textContent).toContain('2 unsaved changes')
    fireEvent.click(within(bar()).getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(toast.success).toHaveBeenCalledWith('Access updated'))
    expect(setPermissions.mock.calls.map(([input]) => input.data)).toEqual([
      { userId: 'teo', permissions: ['dashboard.view', 'users.view'] },
      { userId: 'suni', permissions: ['dashboard.view'] },
    ])
  })

  it('names who could not be saved and keeps their edits only', async () => {
    setPermissions.mockImplementation(({ data }) => {
      if (data.userId === 'suni')
        return Promise.reject(
          new ApiError({
            type: 'about:blank',
            status: 409,
            title: 'Conflict',
            detail: 'Changed by someone else',
          }),
        )
      people = people.map((p) => (p.id === data.userId ? { ...p, ...data } : p))
      return Promise.resolve({})
    })
    show()
    fireEvent.click(box('Users: View, Teo Marchetti'))
    fireEvent.click(box('Users: Create, Sunniva Dahl'))
    fireEvent.click(within(bar()).getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(toast.error).toHaveBeenCalled())
    expect(within(bar()).getByRole('alert').textContent).toBe('Not saved: Sunniva Dahl')
    expect(bar().textContent).toContain('1 unsaved change')
    expect(box('Users: Create, Sunniva Dahl').getAttribute('aria-checked')).toBe('true')
    expect(box('Users: View, Teo Marchetti').getAttribute('aria-checked')).toBe('true')
  })

  it('offers no bar once a permission is back where it was', () => {
    show()
    fireEvent.click(box('Users: View, Teo Marchetti'))
    fireEvent.click(box('Users: View, Teo Marchetti'))
    expect(screen.queryByRole('region', { name: 'Unsaved changes' })).toBeNull()
  })

  it("leaves a Super Admin's own access as it is", () => {
    show()
    expect(screen.queryByRole('checkbox', { name: /Ines Calloway/ })).toBeNull()
  })

  it('only shows the access to staff who may not change it', () => {
    role = 'admin'
    show('teo')
    expect(screen.queryByRole('checkbox')).toBeNull()
    expect(screen.getByText('Read only')).toBeTruthy()
    expect(screen.queryByRole('button', { name: /Select all/ })).toBeNull()
  })

  it('moves between the boxes with the arrow keys, past people who cannot be changed', () => {
    show()
    const first = box('General: Dashboard, Teo Marchetti')
    expect(first.tabIndex).toBe(0)
    first.focus()
    fireEvent.keyDown(first, { key: 'ArrowRight' })
    expect(document.activeElement).toBe(box('General: Dashboard, Sunniva Dahl'))
    fireEvent.keyDown(box('General: Dashboard, Sunniva Dahl'), { key: 'ArrowDown' })
    expect(document.activeElement).toBe(box('Organizations: View, Sunniva Dahl'))
    expect(first.tabIndex).toBe(-1)
  })

  it('switches a whole area for the open person', () => {
    show('teo')
    fireEvent.click(screen.getByRole('button', { name: 'Select all: Users' }))
    expect(bar().textContent).toContain('4 unsaved changes')
    expect(box('Users: Delete, Teo Marchetti').getAttribute('aria-checked')).toBe('true')
  })
})

import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import type { ReactNode } from 'react'
import { IntlProvider } from 'use-intl'
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest'

import type { SessionOut } from '@/api/generated/model'
import { messagesFor } from '@/lib/messages'

import { AppShell, type NavItem } from './app-shell'

let pathname = '/'

vi.mock('@tanstack/react-router', () => ({
  Link: ({ to, children, ...rest }: { to: string; children?: ReactNode }) => (
    <a href={to} {...rest}>
      {children}
    </a>
  ),
  useRouterState: ({ select }: { select: (s: { location: { pathname: string } }) => string }) =>
    select({ location: { pathname } }),
  useNavigate: () => vi.fn(),
}))
vi.mock('@/lib/account-actions', () => ({
  useSignOut: () => vi.fn(),
  useStopLoginAs: () => vi.fn(),
}))

beforeAll(() => {
  window.matchMedia = (query: string) =>
    ({
      matches: false,
      media: query,
      addEventListener: () => undefined,
      removeEventListener: () => undefined,
    }) as unknown as MediaQueryList
})

afterEach(cleanup)

const SESSION = {
  user: { name: 'Demo Admin', email: 'admin@example.com' },
  org: { companyName: 'Demo Industries' },
  impersonation: null,
} as unknown as SessionOut

const NAV: NavItem[] = [
  { to: '/ghg-emission/dashboard', label: 'Dashboard' },
  { to: '/reports', label: 'Reports', activeFor: ['/ghg-emission/report'] },
  {
    to: '/admin/approvals',
    label: 'Approvals',
    badge: <span>3</span>,
    badgeLabel: '3 waiting',
  },
  { to: '#more', label: 'More', items: [{ to: '/admin/role-management', label: 'Roles' }] },
]

function show(at: string) {
  pathname = at
  render(
    <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
      <AppShell
        session={SESSION}
        nav={NAV}
        homeHref="/ghg-emission/dashboard"
        profileHref="/admin/user/setting"
        showThemeToggle={false}
        footerNav={[{ to: '/setting/organization', label: 'Account Settings' }]}
      >
        <p>page</p>
      </AppShell>
    </IntlProvider>,
  )
}

const sidebar = () => screen.getByRole('navigation', { name: 'Main' })

describe('AppShell', () => {
  it('marks the section of a path it owns as current', () => {
    show('/ghg-emission/report/allsites')
    expect(within(sidebar()).getByRole('link', { name: 'Reports' })).toHaveAttribute(
      'aria-current',
      'page',
    )
    expect(screen.getByRole('navigation', { name: 'breadcrumb' })).toHaveTextContent(
      'Demo IndustriesReports',
    )
  })

  it('marks nothing current on the profile page', () => {
    show('/admin/user/setting')
    expect(sidebar().querySelector('[aria-current="page"]')).toBeNull()
    expect(screen.getByRole('navigation', { name: 'breadcrumb' })).toHaveTextContent(
      'Manage Profile',
    )
  })

  it('reads the badge as part of the link name', () => {
    show('/')
    expect(within(sidebar()).getByRole('link', { name: 'Approvals, 3 waiting' })).toBeVisible()
  })

  it('offers exactly the shell links and the profile in the palette', () => {
    show('/')
    fireEvent.click(screen.getByRole('button', { name: 'Search' }))
    const palette = screen.getByRole('dialog')
    expect(
      within(palette)
        .getAllByRole('option')
        .map((o) => o.textContent),
    ).toEqual(['Dashboard', 'Reports', 'Approvals', 'Roles', 'Account Settings', 'Manage Profile'])
  })
})

import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import type { ComponentProps, ReactNode } from 'react'
import { toast } from 'sonner'
import { IntlProvider } from 'use-intl'
import { FileText, Files, Settings, UserRound } from 'lucide-react'
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest'

import type { SessionOut } from '@/api/generated/model'
import { messagesFor } from '@/lib/messages'

import { AppShell, type NavItem } from './app-shell'

let pathname = '/'

vi.mock('@tanstack/react-router', () => ({
  Link: ({
    to,
    search,
    children,
    ...rest
  }: {
    to: string
    search?: true
    children?: ReactNode
  }) => (
    <a href={to} data-search={search} {...rest}>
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

vi.mock('sonner', () => ({ toast: { info: vi.fn(), error: vi.fn(), success: vi.fn() } }))
vi.mock('@/lib/locale-store', () => ({ useChangeLocale: () => vi.fn() }))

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

const openSettings = vi.fn()

function show(
  at: string,
  nav = NAV,
  language: 'enabled' | 'locked' | 'hidden' = 'hidden',
  admin: Pick<ComponentProps<typeof AppShell>, 'crumbs' | 'palette'> = {},
) {
  pathname = at
  const shell = () => (
    <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
      <AppShell
        session={SESSION}
        nav={nav}
        homeHref="/ghg-emission/dashboard"
        accountLinks={[
          { to: '/admin/user/setting', label: 'Manage Profile', icon: UserRound },
          { onOpen: openSettings, label: 'Account Settings', icon: Settings },
        ]}
        showTheme
        language={language}
        {...admin}
      >
        <p>page</p>
      </AppShell>
    </IntlProvider>
  )
  const { rerender } = render(shell())
  return (next: string) => {
    pathname = next
    rerender(shell())
  }
}

const MODULES: NavItem[] = [
  {
    to: '#ghg',
    label: 'GHG Emission',
    icon: FileText,
    items: [{ to: '/sites', label: 'Measure', icon: FileText }],
  },
  {
    to: '#reports',
    label: 'Reports',
    icon: Files,
    items: [
      {
        to: '/ghg-emission/report',
        label: 'GHG Report',
        icon: FileText,
        activeFor: ['/reports'],
      },
    ],
  },
]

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

  it('folds a module and marks its current page', () => {
    show('/reports', MODULES)
    const page = () => within(sidebar()).queryByRole('link', { name: 'GHG Report' })
    expect(page()).toHaveAttribute('aria-current', 'page')
    fireEvent.click(within(sidebar()).getByRole('button', { name: 'Reports' }))
    expect(page()).toBeNull()
  })

  it('keeps a module folded after the sidebar collapses and opens again', () => {
    show('/reports', MODULES)
    fireEvent.click(within(sidebar()).getByRole('button', { name: 'Reports' }))
    const [toggle] = screen.getAllByRole('button', { name: 'Toggle sidebar' })
    fireEvent.click(toggle)
    fireEvent.click(toggle)
    expect(within(sidebar()).getByRole('button', { name: 'Reports' })).toHaveAttribute(
      'aria-expanded',
      'false',
    )
  })

  it('opens the current module alone, and folds it when another opens', () => {
    const go = show('/sites', MODULES)
    const module = (name: string) => within(sidebar()).getByRole('button', { name })
    const expanded = (name: string) => module(name).getAttribute('aria-expanded')
    expect([expanded('GHG Emission'), expanded('Reports')]).toEqual(['true', 'false'])
    fireEvent.click(module('Reports'))
    expect([expanded('GHG Emission'), expanded('Reports')]).toEqual(['false', 'true'])
    // The page's row is folded away, so its module carries the highlight.
    expect(module('GHG Emission')).toHaveAttribute('data-active')
    expect(module('Reports')).not.toHaveAttribute('data-active')
    fireEvent.click(module('GHG Emission'))
    go('/reports')
    expect([expanded('GHG Emission'), expanded('Reports')]).toEqual(['false', 'true'])
  })

  it('keeps the same rows and icons when collapsed', () => {
    show('/ghg-emission/report/allsites', MODULES)
    const icons = () => [...sidebar().querySelectorAll('li svg')].map((svg) => svg.classList.value)
    const before = icons()
    fireEvent.click(screen.getAllByRole('button', { name: 'Toggle sidebar' })[0])
    expect(icons()).toEqual(before)
    expect(within(sidebar()).getByRole('link', { name: 'GHG Report' })).toHaveAttribute(
      'aria-current',
      'page',
    )
    // A module still opens and folds from its icon.
    fireEvent.click(within(sidebar()).getByRole('button', { name: 'GHG Emission' }))
    expect(within(sidebar()).getByRole('link', { name: 'Measure' })).toBeInTheDocument()
  })

  it('keeps the account in the header, with theme and language inside its menu', () => {
    show('/', NAV, 'enabled')
    const header = screen.getByRole('banner')
    expect(within(sidebar()).queryByText('Demo Admin')).toBeNull()
    fireEvent.click(within(header).getByRole('button', { name: 'Account menu' }))
    expect(screen.getByText('admin@example.com')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Dark' }))
    expect(screen.getByRole('button', { name: 'Dark' })).toHaveAttribute('aria-pressed', 'true')
    fireEvent.click(screen.getByRole('button', { name: /^Language/ }))
    expect(screen.getAllByRole('option')).toHaveLength(14)
    fireEvent.click(screen.getByRole('button', { name: 'Language' }))
    fireEvent.click(screen.getByRole('button', { name: 'Account Settings' }))
    expect(openSettings).toHaveBeenCalledOnce()
  })

  it('leaves a locked language in the menu, saying who can turn it on', () => {
    show('/', NAV, 'locked')
    fireEvent.click(screen.getByRole('button', { name: 'Account menu' }))
    fireEvent.click(screen.getByRole('button', { name: /^Language/ }))
    expect(screen.queryAllByRole('option')).toHaveLength(0)
    expect(toast.info).toHaveBeenCalledWith(
      'Contact your administrator or account manager to enable this feature.',
    )
  })

  it('offers exactly the shell links and the profile in the palette', () => {
    show('/')
    fireEvent.click(screen.getByRole('button', { name: 'Search' }))
    const palette = screen.getByRole('dialog')
    expect(
      within(palette)
        .getAllByRole('option')
        .map((o) => o.textContent),
    ).toEqual(['Dashboard', 'Reports', 'Approvals', 'Roles', 'Manage Profile', 'Account Settings'])
  })

  it('leads back through the steps above a page, keeping the search where asked', () => {
    show('/admin/emission-factors/Q1', NAV, 'hidden', {
      crumbs: [
        { label: 'Emission Factors', to: '/admin/emission-factors', keepSearch: true },
        { label: 'Q1 Fuels' },
      ],
    })
    const breadcrumb = screen.getByRole('navigation', { name: 'breadcrumb' })
    const above = within(breadcrumb).getByRole('link', { name: 'Emission Factors' })
    expect(above).toHaveAttribute('href', '/admin/emission-factors')
    expect(above).toHaveAttribute('data-search', 'true')
    expect(breadcrumb).toHaveTextContent('Demo IndustriesEmission FactorsQ1 Fuels')
  })

  it('shows what is open under its entry, which leaves the highlight to it', () => {
    show('/admin/organization/o1', [
      {
        to: '/admin/organization',
        label: 'Organizations',
        current: false,
        below: <a href="/admin/organization/o1">Aurelia Ceramics</a>,
      },
    ])
    expect(within(sidebar()).getByRole('link', { name: 'Aurelia Ceramics' })).toBeVisible()
    expect(within(sidebar()).getByRole('link', { name: 'Organizations' })).not.toHaveAttribute(
      'aria-current',
    )
  })

  it('finds more than pages where the panel offers it, by detail as well', () => {
    const onQuery = vi.fn()
    show('/', NAV, 'hidden', {
      palette: {
        groups: [
          {
            value: 'Organizations',
            items: [
              { id: 'o1', to: '/admin/organization/o1', label: 'Aurelia Ceramics', detail: 'AUR' },
              { id: 'o2', to: '/admin/organization/o2', label: 'Kestrel Foods', detail: 'KES' },
            ],
          },
        ],
        placeholder: 'Organization, user or page',
        onQuery,
        searching: false,
      },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Search' }))
    const palette = screen.getByRole('dialog')
    fireEvent.change(within(palette).getByPlaceholderText('Organization, user or page'), {
      target: { value: 'kes' },
    })
    expect(onQuery.mock.lastCall?.[0]).toBe('kes')
    expect(within(palette).getByRole('option')).toHaveTextContent('Kestrel Foods')
  })
})

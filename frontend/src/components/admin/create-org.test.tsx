import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { toast } from 'sonner'
import { IntlProvider } from 'use-intl'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { messagesFor } from '@/lib/messages'

import { CreateOrg } from './create-org'

type ShouldBlock = (move: Record<'current' | 'next', { pathname: string }>) => boolean

const navigate = vi.fn(() => Promise.resolve())
let blocks: ShouldBlock

vi.mock('@tanstack/react-router', () => ({
  Link: ({ children }: { children?: ReactNode }) => <a href="/">{children}</a>,
  useBlocker: ({ shouldBlockFn }: { shouldBlockFn: ShouldBlock }) => {
    blocks = shouldBlockFn
    return { status: 'idle' }
  },
  useNavigate: () => navigate,
}))
vi.mock('sonner', () => ({ toast: { success: vi.fn(), error: vi.fn(), warning: vi.fn() } }))

const fetchMock = vi.fn<typeof fetch>()
const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': status < 400 ? 'application/json' : 'application/problem+json' },
  })

function serve(create: () => Response, matrix = Promise.resolve()) {
  fetchMock.mockImplementation((input) => {
    const url = input as string
    if (url.includes('/orgs/create')) return Promise.resolve(create())
    if (url.includes('feature-matrix')) return matrix.then(() => json({ catalog: [], states: {} }))
    return Promise.resolve(json([]))
  })
}

async function show() {
  render(
    <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
      <QueryClientProvider
        client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
      >
        <CreateOrg />
      </QueryClientProvider>
    </IntlProvider>,
  )
  await act(() => Promise.resolve())
}

const field = (label: string) => screen.getByLabelText(label)
const create = () => {
  fireEvent.click(screen.getByRole('button', { name: 'Create New Organization' }))
}
const leaves = () =>
  blocks({
    current: { pathname: '/admin/organization/create' },
    next: { pathname: '/admin/organization' },
  })

beforeEach(() => {
  document.cookie = 'csrftoken=abc'
  vi.stubGlobal('fetch', fetchMock)
})
afterEach(() => {
  cleanup()
  fetchMock.mockReset()
  vi.unstubAllGlobals()
  vi.clearAllMocks()
})

describe('CreateOrg', () => {
  it('sends what is filled in and opens the new organization', async () => {
    serve(() => json({ result: { id: 'o9' } }))
    await show()
    fireEvent.change(field('Company Name'), { target: { value: 'Kestrel Foods' } })
    fireEvent.change(field('Admin email'), { target: { value: 'ana@kestrel.example.com' } })
    expect(leaves()).toBe(true)
    create()
    await waitFor(() =>
      expect(navigate).toHaveBeenCalledWith({
        to: '/admin/organization/$orgId',
        params: { orgId: 'o9' },
      }),
    )
    const [, init] = fetchMock.mock.calls.find(([url]) =>
      (url as string).includes('/orgs/create'),
    ) ?? [undefined, undefined]
    expect(JSON.parse((init?.body as FormData).get('payload') as string)).toMatchObject({
      companyName: 'Kestrel Foods',
      adminEmail: 'ana@kestrel.example.com',
    })
    expect(leaves()).toBe(false)
  })

  it('shows every refused field with its reason and goes to the first on the page', async () => {
    serve(() =>
      json(
        {
          type: 'about:blank',
          title: 'Unprocessable',
          status: 422,
          errors: [
            { field: 'adminEmail', message: 'Enter the admin email' },
            { field: 'city', message: 'Enter the city' },
          ],
        },
        422,
      ),
    )
    await show()
    create()
    expect(await screen.findByText('Enter the city')).toBeInTheDocument()
    expect(screen.getByText('Enter the admin email')).toBeInTheDocument()
    expect(field('City')).toHaveFocus()
    expect(toast.error).toHaveBeenCalledOnce()
    expect(navigate).not.toHaveBeenCalled()
  })

  it('creates a custom plan only once its feature access is there', async () => {
    let answer: () => void = () => undefined
    serve(() => json({ result: { id: 'o9' } }), new Promise<void>((resolve) => (answer = resolve)))
    await show()
    const button = screen.getByRole('button', { name: 'Create New Organization' })
    expect(button).toBeEnabled()
    fireEvent.click(field('Plan'))
    const custom = await screen.findByRole('option', { name: 'Custom' })
    fireEvent.mouseMove(custom)
    fireEvent.pointerDown(custom)
    fireEvent.click(custom)
    await waitFor(() => expect(button).toBeDisabled())
    answer()
    await waitFor(() => expect(button).toBeEnabled())
  })

  it('leaves an untouched form without asking', async () => {
    serve(() => json({}))
    await show()
    expect(leaves()).toBe(false)
  })
})

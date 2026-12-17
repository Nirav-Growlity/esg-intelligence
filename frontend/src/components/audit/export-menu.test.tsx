import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { toast } from 'sonner'
import { IntlProvider } from 'use-intl'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import type { AuditSearch } from '@/lib/audit'
import { messagesFor } from '@/lib/messages'

import { ExportMenu } from './export-menu'

vi.mock('sonner', () => ({ toast: { error: vi.fn() } }))

const fetchMock = vi.fn<typeof fetch>()

function show(variant: 'org' | 'growlity', search: AuditSearch) {
  return render(
    <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
      <ExportMenu variant={variant} search={search} />
    </IntlProvider>,
  )
}

async function pick(item: string) {
  fireEvent.click(screen.getByRole('button', { name: 'Export' }))
  const option = await screen.findByRole('menuitem', { name: item })
  await act(async () => {
    fireEvent.click(option)
    await new Promise((resolve) => setTimeout(resolve, 0))
  })
}

beforeEach(() => {
  vi.stubGlobal('fetch', fetchMock)
  document.cookie = 'csrftoken=token'
  URL.createObjectURL = vi.fn(() => 'blob:export')
  URL.revokeObjectURL = vi.fn()
})

afterEach(() => {
  cleanup()
  fetchMock.mockReset()
  vi.unstubAllGlobals()
  vi.clearAllMocks()
})

describe('ExportMenu', () => {
  it('asks for a date range before exporting', async () => {
    show('org', { module: ['ghg'] })

    await pick('CSV file')

    expect(fetchMock).not.toHaveBeenCalled()
    expect(toast.error).toHaveBeenCalledWith('Pick a date range of up to 1 year to export')
  })

  it("downloads the org file for the current filters, without Growlity's org pick", async () => {
    const clicked = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
    fetchMock.mockResolvedValueOnce(
      new Response('csv', {
        status: 200,
        headers: {
          'Content-Disposition': 'attachment; filename="audit-log-2026-01-01-to-2026-01-31.csv"',
        },
      }),
    )
    show('org', {
      from: '2026-01-01',
      to: '2026-01-31',
      module: ['ghg'],
      orgId: 'someone-else',
      page: 3,
    })

    await pick('CSV file')

    const [requested, init] = fetchMock.mock.calls[0]
    expect(init?.method).toBe('POST')
    expect(new Headers(init?.headers).get('X-CSRFToken')).toBe('token')
    const url = new URL(requested as string, 'http://x')
    expect(url.pathname).toBe('/api/v1/audit/org/export')
    expect(Object.fromEntries(url.searchParams)).toEqual({
      from: '2026-01-01',
      to: '2026-01-31',
      module: 'ghg',
      format: 'csv',
    })
    const link = clicked.mock.contexts[0] as HTMLAnchorElement
    expect(link.download).toBe('audit-log-2026-01-01-to-2026-01-31.csv')
  })

  it('sends the picked org on Growlity and shows the server refusal', async () => {
    fetchMock.mockResolvedValueOnce(
      Response.json(
        { status: 429, detail: 'Too many exports, try again in a minute' },
        { status: 429, headers: { 'Content-Type': 'application/problem+json' } },
      ),
    )
    show('growlity', { from: '2026-01-01', to: '2026-01-31', orgId: 'org-1' })

    await pick('Excel file')

    const url = new URL(fetchMock.mock.calls[0][0] as string, 'http://x')
    expect(url.pathname).toBe('/api/v1/audit/growlity/export')
    expect(url.searchParams.get('orgId')).toBe('org-1')
    expect(url.searchParams.get('format')).toBe('xlsx')
    expect(url.searchParams.has('platformOnly')).toBe(false)
    expect(toast.error).toHaveBeenCalledWith('Too many exports, try again in a minute')
  })
})

import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { toast } from 'sonner'
import { IntlProvider } from 'use-intl'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import type { GhgReportIn } from '@/api/generated/model'
import type { FeatureStates } from '@/lib/access'
import { messagesFor } from '@/lib/messages'

import { ReportActions } from './report-actions'

vi.mock('sonner', () => ({ toast: { info: vi.fn(), error: vi.fn() } }))

const BODY: GhgReportIn = {
  locale: 'en',
  siteId: null,
  myear: null,
  start: '2026-01-01',
  end: '2026-12-31',
  exportedAtLabel: '16 Dec 2026, 10:00 (UTC)',
  siteName: 'All Sites',
}

const fetchMock = vi.fn<typeof fetch>()

function features(download: string, summary: string): FeatureStates {
  return {
    reports: 'enabled',
    'reports.ghg': 'enabled',
    'reports.ghg.download': download,
    'reports.ghg_client_ready': summary,
  }
}

function show(states: FeatureStates) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
      <QueryClientProvider client={client}>
        <ReportActions features={states} request={() => BODY} sites={[]} siteIds={[]} />
      </QueryClientProvider>
    </IntlProvider>,
  )
}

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

describe('ReportActions', () => {
  it('shows "Report locked" when no report action is enabled', () => {
    show(features('locked', 'locked'))
    expect(screen.getByText('Report locked')).toBeInTheDocument()
    expect(screen.queryByRole('button')).not.toBeInTheDocument()
  })

  it('shows nothing when both actions are hidden', () => {
    const { container } = show(features('hidden', 'hidden'))
    expect(container).toBeEmptyDOMElement()
  })

  it('locks only the action whose key is locked', () => {
    show(features('enabled', 'locked'))
    expect(screen.getByRole('button', { name: 'PDF' })).toBeEnabled()
    expect(screen.getByRole('button', { name: 'Excel' })).toBeEnabled()
    const summary = screen.getByRole('button', { name: 'Summary report' })
    expect(summary).toHaveAttribute('aria-disabled', 'true')

    fireEvent.click(summary)
    expect(toast.info).toHaveBeenCalledWith(
      'Contact your administrator or account manager to enable this feature.',
    )
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('hides the PDF and Excel buttons when the download key is hidden', () => {
    show(features('hidden', 'enabled'))
    expect(screen.queryByRole('button', { name: 'PDF' })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Summary report' })).toBeEnabled()
  })

  it('posts the PDF request and toasts the server detail on failure', async () => {
    fetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify({ type: 'about:blank', title: 'Error', status: 500, detail: 'Boom.' }),
        { status: 500, headers: { 'Content-Type': 'application/problem+json' } },
      ),
    )
    show(features('enabled', 'enabled'))

    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'PDF' }))
      await Promise.resolve()
    })

    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/v1/reports/ghg/pdf?locale=en')
    expect(JSON.parse(init?.body as string)).toEqual(BODY)
    expect(toast.error).toHaveBeenCalledWith('Boom.')
    expect(screen.getByRole('button', { name: 'PDF' })).toBeEnabled()
  })

  it('downloads the workbook under the Content-Disposition name', async () => {
    const clicked = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
    URL.createObjectURL = vi.fn(() => 'blob:workbook')
    URL.revokeObjectURL = vi.fn()
    fetchMock.mockResolvedValueOnce(
      // A string body: jsdom's Blob has no stream(), which Node's Response needs on some versions.
      new Response('xlsx', {
        status: 200,
        headers: {
          'Content-Disposition':
            'attachment; filename="ghg-report-2026.xlsx"; filename*=UTF-8\'\'ghg-report-2026.xlsx',
        },
      }),
    )
    show(features('enabled', 'enabled'))

    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'Excel' }))
      await new Promise((resolve) => setTimeout(resolve, 0))
    })

    const url = fetchMock.mock.calls[0][0] as string
    expect(url).toContain('/api/v1/reports/ghg/xlsx?')
    expect(url).not.toContain('siteId')
    expect(url).not.toContain('null')
    expect(clicked).toHaveBeenCalledOnce()
    const link = clicked.mock.contexts[0] as HTMLAnchorElement
    expect(link.download).toBe('ghg-report-2026.xlsx')
  })
})

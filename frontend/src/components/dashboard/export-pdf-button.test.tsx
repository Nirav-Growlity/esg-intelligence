import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { toast } from 'sonner'
import { IntlProvider } from 'use-intl'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import type { Filters } from '@/lib/dashboard/filters'
import { messagesFor } from '@/lib/messages'

import { ExportPdfButton } from './export-pdf-button'

vi.mock('sonner', () => ({ toast: { success: vi.fn(), error: vi.fn() } }))

const FY: Filters = {
  yearType: 'FY',
  fromYear: 2025,
  fromMonth: 4,
  toYear: 2026,
  toMonth: 3,
  baselineYear: 2024,
  emissionType: 'ghg_protocol',
  scope1: 'breakdown',
  scope2: 'total',
}

const fetchMock = vi.fn<typeof fetch>()

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: {
      'Content-Type': status < 400 ? 'application/json' : 'application/problem+json',
    },
  })

function show(filters: Filters = FY, site = 'allsites') {
  render(
    <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
      <ExportPdfButton filters={filters} site={site} />
    </IntlProvider>,
  )
}

async function click() {
  await act(async () => {
    fireEvent.click(screen.getByRole('button', { name: 'Export as PDF' }))
    await Promise.resolve()
  })
}

async function advance(ms: number) {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms)
  })
}

beforeEach(() => {
  vi.useFakeTimers()
  vi.stubGlobal('fetch', fetchMock)
  document.cookie = 'csrftoken=abc'
})

afterEach(() => {
  cleanup()
  vi.useRealTimers()
  fetchMock.mockReset()
  vi.unstubAllGlobals()
  vi.clearAllMocks()
})

describe('ExportPdfButton', () => {
  it('posts the dashboard filters, polls every 3 s and downloads the file', async () => {
    const clicked = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
    fetchMock
      .mockResolvedValueOnce(json({ jobId: 'job-1' }, 202))
      .mockResolvedValueOnce(json({ status: 'processing' }))
      .mockResolvedValueOnce(
        json({
          status: 'completed',
          downloadUrl: 'https://files.example/r.pdf',
          fileName: 'dashboard-report.pdf',
        }),
      )
    show(FY, 'site-1')

    await click()

    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/v1/reports/dashboard/pdf')
    expect(JSON.parse(init?.body as string)).toEqual({
      site: 'site-1',
      yearType: 'FY',
      fromYear: 2025,
      fromMonth: 4,
      toYear: 2026,
      toMonth: 3,
      baselineYear: 2024,
      scope3View: 'ghg_protocol',
      scope1ViewMode: 'breakdown',
      scope2ViewMode: 'total',
    })
    expect(screen.getByRole('button', { name: 'Generating PDF...' })).toBeDisabled()

    await advance(3000)
    expect(fetchMock.mock.calls[1][0]).toBe('/api/v1/reports/jobs/job-1')
    expect(clicked).not.toHaveBeenCalled()

    await advance(3000)
    expect(clicked).toHaveBeenCalledOnce()
    expect(screen.getByRole('button', { name: 'Export as PDF' })).toBeEnabled()
  })

  it('leaves the baseline out of a Timeframe', async () => {
    fetchMock.mockResolvedValueOnce(json({ jobId: 'job-1' }, 202))
    show({ ...FY, yearType: 'TIMEFRAME', emissionType: null })

    await click()

    const body = JSON.parse(fetchMock.mock.calls[0][1]?.body as string) as Record<string, unknown>
    expect(body).not.toHaveProperty('baselineYear')
    expect(body).not.toHaveProperty('scope3View')
  })

  it('says so when the export cannot start', async () => {
    fetchMock.mockResolvedValueOnce(
      json({ type: 'about:blank', title: 'Forbidden', status: 403 }, 403),
    )
    show()

    await click()

    expect(toast.error).toHaveBeenCalledWith('Failed to start PDF export. Please try again.')
    expect(screen.getByRole('button', { name: 'Export as PDF' })).toBeEnabled()
  })

  it('shows the job error message', async () => {
    fetchMock
      .mockResolvedValueOnce(json({ jobId: 'job-1' }, 202))
      .mockResolvedValueOnce(json({ status: 'error', message: 'Feature unavailable' }))
    show()

    await click()
    await advance(3000)

    expect(toast.error).toHaveBeenCalledWith('Failed to export PDF: Feature unavailable')
  })

  it('ignores failed polls and gives up after 120 s', async () => {
    fetchMock.mockResolvedValueOnce(json({ jobId: 'job-1' }, 202))
    fetchMock.mockResolvedValue(json({ type: 'about:blank', title: 'Oops', status: 500 }, 500))
    show()

    await click()
    await advance(120_000)
    expect(toast.error).not.toHaveBeenCalled()

    await advance(3000)
    expect(toast.error).toHaveBeenCalledWith('PDF generation timed out. Please try again later.')
    expect(screen.getByRole('button', { name: 'Export as PDF' })).toBeEnabled()
  })
})

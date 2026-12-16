import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { toast } from 'sonner'
import { IntlProvider } from 'use-intl'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import type { SiteListRow } from '@/api/generated/model'
import { messagesFor } from '@/lib/messages'
import {
  clientReadySchema,
  runClientReady,
  useClientReadyRun,
  WORD_TIMEOUT_MS,
} from '@/lib/reports/client-ready'

import { ClientReadyDialog } from './client-ready-dialog'

vi.mock('sonner', () => ({
  toast: { loading: vi.fn(() => 'toast-1'), success: vi.fn(), error: vi.fn(), info: vi.fn() },
}))

const fetchMock = vi.fn<typeof fetch>()

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: {
      'Content-Type': status < 400 ? 'application/json' : 'application/problem+json',
    },
  })

const site = (id: string, name: string) => ({ id, name }) as SiteListRow
const SITES = [site('s1', 'Pune Plant'), site('s2', 'Mumbai Office')]

const YEARS = [2025, 2024, 2023, 2022, 2021].map((startYear) => ({
  startYear,
  label: `FY ${startYear}-${String(startYear + 1).slice(-2)}`,
  periodLabel: `Apr ${startYear} to Feb ${startYear + 1}`,
  isComplete: startYear !== 2025,
}))

const MESSAGES = {
  generating: 'Generating summary report (Word)...',
  success: 'Summary report (Word) downloaded successfully!',
  failed: 'Unable to generate Word report.',
  timedOut: 'Summary report (Word) timed out. Please try again later.',
}

function show(onOpenChange = vi.fn()) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
      <QueryClientProvider client={client}>
        <ClientReadyDialog open onOpenChange={onOpenChange} sites={SITES} initialSiteIds={[]} />
      </QueryClientProvider>
    </IntlProvider>,
  )
  return onOpenChange
}

beforeEach(() => {
  vi.stubGlobal('fetch', fetchMock)
  document.cookie = 'csrftoken=abc'
})

afterEach(() => {
  cleanup()
  vi.useRealTimers()
  fetchMock.mockReset()
  vi.unstubAllGlobals()
  vi.clearAllMocks()
  useClientReadyRun.setState({ format: null })
})

describe('clientReadySchema', () => {
  const schema = clientReadySchema({ selectSite: 'site', selectYear: 'year', maxYears: 'max' })
  const valid = {
    siteIds: ['s1'],
    financialYears: [2024],
    scope3Selection: 'defra',
    format: 'pptx',
  }
  const issue = (value: unknown) => schema.safeParse(value).error?.issues[0]?.message

  it('takes one to four financial years', () => {
    expect(schema.safeParse(valid).success).toBe(true)
    expect(schema.safeParse({ ...valid, financialYears: [2021, 2022, 2023, 2024] }).success).toBe(
      true,
    )
    expect(issue({ ...valid, financialYears: [] })).toBe('year')
    expect(issue({ ...valid, financialYears: [2021, 2022, 2023, 2024, 2025] })).toBe('max')
  })

  it('needs a site', () => {
    expect(issue({ ...valid, siteIds: [] })).toBe('site')
  })
})

describe('ClientReadyDialog', () => {
  it('asks for a year, and stops at four', async () => {
    fetchMock.mockResolvedValue(json({ financialYears: YEARS, scope3Selection: 'defra' }))
    const onOpenChange = show()

    expect(await screen.findByText('FY 2025-26')).toBeInTheDocument()
    expect(fetchMock.mock.calls[0][0]).toBe('/api/v1/reports/client-ready/options?siteIds=s1%2Cs2')
    expect(screen.getByText('Apr 2025 to Feb 2026')).toBeInTheDocument()
    expect(screen.getAllByText('(12 Months Complete)')).toHaveLength(4)
    // DEFRA-only org: no Scope 3 choice.
    expect(screen.queryByText('Scope 3 Accounting Methodology')).not.toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Generate' }))
    expect(await screen.findByText('Please select at least one financial year.')).toBeVisible()
    expect(onOpenChange).not.toHaveBeenCalled()

    const boxes = screen.getAllByRole('checkbox')
    for (const box of boxes.slice(0, 4)) fireEvent.click(box)
    expect(screen.getByText('4/4')).toBeInTheDocument()
    expect(boxes[4]).toHaveAttribute('aria-disabled', 'true')
  })

  it('offers the Scope 3 choice to an org on both', async () => {
    fetchMock.mockResolvedValue(json({ financialYears: YEARS, scope3Selection: 'both' }))
    show()
    expect(await screen.findByText('Scope 3 Accounting Methodology')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'GHG Protocol' })).toBeInTheDocument()
  })

  it('closes, toasts and posts the Word request', async () => {
    fetchMock
      .mockResolvedValueOnce(json({ financialYears: YEARS, scope3Selection: 'both' }))
      // Refused at once, so no poll outlives the test; the job flow is tested below.
      .mockResolvedValueOnce(
        json({ type: 'about:blank', title: 'Forbidden', status: 403, detail: 'No access.' }, 403),
      )
    const onOpenChange = show()

    await screen.findByText('FY 2024-25')
    fireEvent.click(screen.getAllByRole('checkbox')[1])
    fireEvent.click(screen.getByRole('button', { name: 'GHG Protocol' }))
    fireEvent.click(screen.getByRole('button', { name: 'Word' }))
    fireEvent.click(screen.getByRole('button', { name: 'Generate' }))

    await waitFor(() => expect(onOpenChange).toHaveBeenCalledWith(false))
    expect(toast.loading).toHaveBeenCalledWith('Generating summary report (Word)...')
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2))
    const [url, init] = fetchMock.mock.calls[1]
    expect(url).toBe('/api/v1/reports/client-ready/generate')
    expect(JSON.parse(init?.body as string)).toEqual({
      siteIds: null,
      format: 'docx',
      financialYears: [2024],
      scope3Selection: 'ghg_protocol',
      locale: 'en',
    })
    await waitFor(() =>
      expect(toast.error).toHaveBeenCalledWith('No access.', { id: 'toast-1', duration: 4000 }),
    )
  })
})

describe('runClientReady', () => {
  const body = { siteIds: null, format: 'docx' as const, financialYears: [2024], locale: 'en' }

  async function advance(ms: number) {
    await act(async () => {
      await vi.advanceTimersByTimeAsync(ms)
    })
  }

  it('polls the Word job every 3 s, then downloads and turns the toast to success', async () => {
    vi.useFakeTimers()
    const clicked = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
    fetchMock
      .mockResolvedValueOnce(json({ jobId: 'job-9' }, 202))
      .mockResolvedValueOnce(json({ status: 'processing', stage: 'ai', progress: 40 }))
      .mockResolvedValueOnce(
        json({
          status: 'completed',
          downloadUrl: 'https://files.example/summary.docx',
          fileName: 'GHG-Client-Ready-Demo-FY-2024-25.docx',
        }),
      )

    const run = runClientReady(body, MESSAGES)
    await advance(0)
    expect(toast.loading).toHaveBeenCalledWith(MESSAGES.generating)
    expect(await runClientReady(body, MESSAGES)).toBe(false)

    await advance(3000)
    expect(fetchMock.mock.calls[1][0]).toBe('/api/v1/reports/jobs/job-9')
    expect(clicked).not.toHaveBeenCalled()

    await advance(3000)
    expect(await run).toBe(true)
    expect(clicked).toHaveBeenCalledOnce()
    expect((clicked.mock.contexts[0] as HTMLAnchorElement).download).toBe(
      'GHG-Client-Ready-Demo-FY-2024-25.docx',
    )
    expect(toast.success).toHaveBeenCalledWith(MESSAGES.success, { id: 'toast-1', duration: 3000 })
    expect(useClientReadyRun.getState().format).toBeNull()
  })

  it('shows the job message when the Word job fails', async () => {
    vi.useFakeTimers()
    fetchMock
      .mockResolvedValueOnce(json({ jobId: 'job-9' }, 202))
      .mockResolvedValueOnce(json({ status: 'error', message: 'Cover image timed out.' }))

    const run = runClientReady(body, MESSAGES)
    await advance(3000)
    await run

    expect(toast.error).toHaveBeenCalledWith('Cover image timed out.', {
      id: 'toast-1',
      duration: 4000,
    })
  })

  it('gives up after four minutes, ignoring failed polls', async () => {
    vi.useFakeTimers()
    fetchMock.mockResolvedValueOnce(json({ jobId: 'job-9' }, 202))
    fetchMock.mockResolvedValue(json({ type: 'about:blank', title: 'Oops', status: 500 }, 500))

    const run = runClientReady(body, MESSAGES)
    await advance(WORD_TIMEOUT_MS)
    expect(toast.error).not.toHaveBeenCalled()

    await advance(3000)
    await run
    expect(toast.error).toHaveBeenCalledWith(MESSAGES.timedOut, { id: 'toast-1', duration: 4000 })
    expect(useClientReadyRun.getState().format).toBeNull()
  })

  it('shows the server detail when generation is refused', async () => {
    fetchMock.mockResolvedValueOnce(
      json(
        {
          type: 'about:blank',
          title: 'Bad Request',
          status: 400,
          detail: 'One or more selected financial years have no reportable data.',
        },
        400,
      ),
    )
    await runClientReady({ ...body, format: 'pptx' }, MESSAGES)
    expect(toast.error).toHaveBeenCalledWith(
      'One or more selected financial years have no reportable data.',
      { id: 'toast-1', duration: 4000 },
    )
  })
})

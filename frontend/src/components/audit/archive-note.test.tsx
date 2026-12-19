import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { IntlProvider } from 'use-intl'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import type { ArchiveState } from '@/api/generated/model'
import type { AuditSearch } from '@/lib/audit'
import { messagesFor } from '@/lib/messages'

import type { Variant } from './api'
import { ArchiveNote } from './archive-note'

const fetchMock = vi.fn<typeof fetch>()
const YEARS = [
  { id: 'a2', label: 'FY2022-23', startYear: 2022 },
  { id: 'a1', label: 'FY2021-22', startYear: 2021 },
]

function show(
  variant: Variant,
  archive: Partial<ArchiveState>,
  search: AuditSearch = {},
  onPickYear = vi.fn(),
) {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
        <ArchiveNote
          variant={variant}
          archive={{ years: YEARS, showing: [], notice: null, ...archive }}
          search={search}
          onPickYear={onPickYear}
        />
      </IntlProvider>
    </QueryClientProvider>,
  )
  return onPickYear
}

beforeEach(() => {
  vi.stubGlobal('fetch', fetchMock)
  document.cookie = 'csrftoken=token'
})

afterEach(() => {
  cleanup()
  fetchMock.mockReset()
  vi.unstubAllGlobals()
})

describe('ArchiveNote', () => {
  it('asks a platform viewer to pick an organization', () => {
    show('growlity', { years: [], notice: 'org' })

    expect(screen.getByRole('status').textContent).toBe(
      'Older years are archived. Pick an organization to see them.',
    )
  })

  it('offers one archived year at a time for a longer range', () => {
    const onPickYear = show('org', { notice: 'range' })

    fireEvent.click(screen.getByRole('button', { name: 'FY2021-22' }))

    expect(onPickYear).toHaveBeenCalledWith({
      from: '2021-04-01',
      to: '2022-03-31',
      page: undefined,
    })
  })

  it('offers the raw file on Growlity Audit Logs only', async () => {
    fetchMock.mockResolvedValue(
      new Response(JSON.stringify({ url: 'https://files.example/a1', sha256: 'x' }), {
        headers: { 'Content-Type': 'application/json' },
      }),
    )
    show('growlity', { showing: ['FY2021-22'] })

    expect(screen.getByRole('status').textContent).toContain('Showing archived data (FY2021-22).')
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'Download raw file FY2021-22' }))
      await new Promise((resolve) => setTimeout(resolve, 0))
    })

    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toContain('/api/v1/audit/growlity/archives/a1')
    expect(init?.method).toBe('POST')
  })

  it('shows no raw file on Admin Logs or the org screen', () => {
    show('admin', { showing: ['FY2021-22'] })
    cleanup()
    show('org', { showing: ['FY2021-22'] })

    expect(screen.queryByRole('button', { name: /Download raw file/ })).toBeNull()
  })

  it('points a record search with no start date at the archived years', () => {
    show('org', {}, { objectId: 'abc' })

    expect(screen.getByRole('status').textContent).toContain('Earlier history may be archived.')
    expect(screen.getByRole('button', { name: 'FY2022-23' })).toBeTruthy()
  })

  it('says nothing when no archive is involved', () => {
    show('org', {})

    expect(screen.queryByRole('status')).toBeNull()
  })
})

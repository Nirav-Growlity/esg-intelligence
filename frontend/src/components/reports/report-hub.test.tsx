import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import type { ReactNode } from 'react'
import { toast } from 'sonner'
import { IntlProvider } from 'use-intl'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { FeatureStates } from '@/lib/access'
import { messagesFor } from '@/lib/messages'
import { filterReports, hubReports } from '@/lib/reports/hub'

import { ReportHub } from './report-hub'

vi.mock('sonner', () => ({ toast: { info: vi.fn() } }))
vi.mock('@tanstack/react-router', () => ({
  Link: ({ children, className }: { children: ReactNode; className?: string }) => (
    <a href="/ghg-emission/report/allsites" className={className}>
      {children}
    </a>
  ),
}))

const ENABLED: FeatureStates = {
  reports: 'enabled',
  'reports.ghg': 'enabled',
  'reports.ghg.preview': 'enabled',
}

function show(features: FeatureStates = ENABLED) {
  render(
    <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
      <ReportHub features={features} />
    </IntlProvider>,
  )
}

afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

describe('ReportHub', () => {
  it('links the GHG report to all sites', () => {
    show()
    expect(screen.getByRole('link', { name: /GHG Emissions Report/ })).toHaveAttribute(
      'href',
      '/ghg-emission/report/allsites',
    )
  })

  it('filters by title and category, and resets', () => {
    show()
    const search = screen.getByRole('searchbox', { name: 'Search reports' })

    fireEvent.change(search, { target: { value: 'climate' } })
    expect(screen.getByText('GHG Emissions Report')).toBeInTheDocument()

    fireEvent.change(search, { target: { value: 'brsr' } })
    expect(screen.queryByText('GHG Emissions Report')).not.toBeInTheDocument()
    expect(screen.getByText('No reports match your filter')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Reset all filters' }))
    expect(screen.getByText('GHG Emissions Report')).toBeInTheDocument()
    expect(search).toHaveValue('')
  })

  it('locks the card unless its preview key is enabled', () => {
    show({ ...ENABLED, 'reports.ghg.preview': 'locked' })
    expect(screen.queryByRole('link')).not.toBeInTheDocument()
    const card = screen.getByRole('button', { name: /GHG Emissions Report/ })
    expect(card).toHaveAttribute('aria-disabled', 'true')

    fireEvent.click(card)
    expect(toast.info).toHaveBeenCalledWith(
      'Contact your administrator or account manager to enable this feature.',
    )
  })

  it('has nothing to show when the GHG report is hidden', () => {
    show({ ...ENABLED, 'reports.ghg': 'hidden' })
    expect(screen.getByText('No reports are available')).toBeInTheDocument()
    expect(screen.queryByRole('searchbox')).not.toBeInTheDocument()
  })
})

describe('filterReports', () => {
  const reports = hubReports(ENABLED, { ghgTitle: 'GHG Emissions Report', ghgCategory: 'Climate' })

  it('matches the status', () => {
    expect(filterReports(reports, '', 'ready')).toHaveLength(1)
    expect(filterReports(reports, '', 'upload_required')).toHaveLength(0)
    expect(filterReports(reports, '', 'in_development')).toHaveLength(0)
  })

  it('matches text case-insensitively, trimmed', () => {
    expect(filterReports(reports, '  ghg ', 'all')).toHaveLength(1)
    expect(filterReports(reports, 'esg score', 'all')).toHaveLength(0)
  })
})

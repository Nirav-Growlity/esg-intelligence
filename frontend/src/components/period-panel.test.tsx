import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import type { ReactNode } from 'react'
import { IntlProvider } from 'use-intl'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { FiltersBar } from '@/components/dashboard/filters-bar'
import { PeriodPicker } from '@/components/period-picker'
import { resolveFilters } from '@/lib/dashboard/filters'
import { messagesFor } from '@/lib/messages'
import { ALL_MONTHS } from '@/lib/period'

const show = (children: ReactNode) =>
  render(
    <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
      {children}
    </IntlProvider>,
  )
const button = (name: string | RegExp) => screen.getByRole('button', { name })

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'], now: new Date('2026-05-15T06:00:00Z') })
})
afterEach(() => {
  cleanup()
  vi.useRealTimers()
})

describe('the dashboard period', () => {
  const bar = (search: Parameters<typeof resolveFilters>[0]) => {
    const onFilters = vi.fn()
    show(
      <FiltersBar
        filters={resolveFilters(search)}
        site="allsites"
        sites={[]}
        allSites
        onFilters={onFilters}
        onSite={vi.fn()}
      />,
    )
    fireEvent.click(button(/^Reporting Year/))
    return onFilters
  }

  it('says the year and what it is compared with', () => {
    bar({ year: '2025-26', baselineYear: 2023 })
    expect(button('Reporting Year 2025-26 vs 2023-24')).toBeInTheDocument()
  })

  it('picks a year and keeps the comparison', () => {
    const onFilters = bar({ year: 2026, baselineYear: 2024 })
    fireEvent.click(within(screen.getByRole('group', { name: 'Year' })).getByText('2025'))
    expect(onFilters).toHaveBeenCalledWith(
      expect.objectContaining({ fromYear: 2025, toYear: 2025, toMonth: 12, baselineYear: 2024 }),
    )
  })

  it('compares with the year before when switched on, and with nothing when off', () => {
    const on = bar({ year: 2026 })
    fireEvent.click(screen.getByRole('switch'))
    expect(on).toHaveBeenCalledWith(expect.objectContaining({ baselineYear: 2025 }))
    cleanup()
    const off = bar({ year: 2026, baselineYear: 2024 })
    fireEvent.click(screen.getByRole('switch'))
    expect(off).toHaveBeenCalledWith(expect.objectContaining({ baselineYear: null }))
  })

  it('keeps an older year from a shared link, first in the grid', () => {
    bar({ year: 2010 })
    const years = within(screen.getByRole('group', { name: 'Year' })).getAllByRole('button')
    expect(years[0]).toHaveTextContent('2010')
    expect(years[0]).toHaveAttribute('aria-pressed', 'true')
    expect(years).toHaveLength(11)
  })

  it('has no comparison for a timeframe', () => {
    bar({ fromYear: 2025, fromMonth: 3, toYear: 2026, toMonth: 2 })
    expect(screen.queryByRole('switch')).toBeNull()
    expect(screen.getByRole('combobox', { name: 'From Month' })).toHaveTextContent('March')
  })
})

describe('the month picker', () => {
  const picker = (month: string, year: string, allMonths?: string) => {
    const onChange = vi.fn()
    show(
      <PeriodPicker
        month={month}
        year={year}
        firstYear={2024}
        allMonths={allMonths}
        onChange={onChange}
      />,
    )
    fireEvent.click(button(/^Month/))
    return onChange
  }

  it('refuses the months still to come, and changes nothing until a month is picked', () => {
    const onChange = picker('5', '2026')
    expect(button('Jun')).toBeDisabled()
    fireEvent.click(button('Previous'))
    expect(onChange).not.toHaveBeenCalled()
    expect(button('Jun')).toBeEnabled()
    fireEvent.click(button('Jun'))
    expect(onChange).toHaveBeenCalledWith({ month: '6', year: '2025' })
  })

  it('stops at the first year offered and at this year', () => {
    picker('5', '2024')
    expect(button('Previous')).toBeDisabled()
    fireEvent.click(button('Next'))
    fireEvent.click(button('Next'))
    expect(button('Next')).toBeDisabled()
  })

  it('keeps a financial-year link', () => {
    picker('5', '2025-26')
    expect(button('Month May 2025-26')).toBeInTheDocument()
    expect(screen.getByRole('combobox', { name: 'Year' })).toHaveTextContent('2025-26')
  })

  it('offers the whole year where the screen has one', () => {
    const onChange = picker('5', '2026', 'All Months')
    fireEvent.click(button('All Months'))
    expect(onChange).toHaveBeenCalledWith({ month: ALL_MONTHS, year: '2026' })
  })
})

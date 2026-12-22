import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { IntlProvider } from 'use-intl'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { messagesFor } from '@/lib/messages'
import { useEnglishUnless } from '@/lib/use-english-unless'

import { LanguageList } from './language-picker'

const fetchMock = vi.fn()

beforeEach(() => {
  fetchMock.mockReset()
  fetchMock.mockResolvedValue(
    new Response(JSON.stringify({ locale: 'de' }), {
      status: 200,
      headers: { 'Content-Type': 'application/json' },
    }),
  )
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

const picked = vi.fn()

function show() {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
        <LanguageList onPicked={picked} />
      </IntlProvider>
    </QueryClientProvider>,
  )
}

describe('LanguageList', () => {
  it('lists the fourteen languages by English and native name, the current one marked', () => {
    show()

    const options = screen.getAllByRole('option')
    expect(options).toHaveLength(14)
    expect(options[1]).toHaveTextContent('German')
    expect(options[1]).toHaveTextContent('Deutsch')
    expect(options[1]).toHaveTextContent('de')
    expect(options[0]).toHaveAttribute('data-current')
    expect(options[1]).not.toHaveAttribute('data-current')
  })

  it('filters by English name, native name or code', () => {
    show()
    const search = screen.getByRole('combobox')

    fireEvent.change(search, { target: { value: 'deu' } })
    expect(screen.getAllByRole('option').map((o) => o.textContent)).toEqual([
      expect.stringContaining('German'),
    ])

    fireEvent.change(search, { target: { value: 'suomi' } })
    expect(screen.getAllByRole('option')).toHaveLength(1)
    expect(screen.getByRole('option')).toHaveTextContent('Finnish')

    // "Chinese" holds "hi" too, as today's search finds it.
    fireEvent.change(search, { target: { value: 'HI' } })
    const names = screen.getAllByRole('option').map((o) => o.textContent)
    expect(names).toEqual([expect.stringContaining('Chinese'), expect.stringContaining('Hindi')])

    fireEvent.change(search, { target: { value: 'klingon' } })
    expect(screen.queryAllByRole('option')).toHaveLength(0)
    expect(screen.getByText('No matching languages found')).toBeInTheDocument()
  })

  it('posts the chosen language', async () => {
    show()

    fireEvent.click(screen.getByRole('option', { name: /German/ }))

    await waitFor(() =>
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/v1/accounts/locale',
        expect.objectContaining({ method: 'POST', body: JSON.stringify({ locale: 'de' }) }),
      ),
    )
  })

  it('choosing the current language does nothing', () => {
    show()

    fireEvent.click(screen.getByRole('option', { name: /English/ }))

    expect(fetchMock).not.toHaveBeenCalled()
    expect(picked).toHaveBeenCalled()
  })
})

describe('useEnglishUnless', () => {
  function Org({ state }: { state: 'enabled' | 'locked' | 'hidden' }) {
    useEnglishUnless(state)
    return null
  }
  function showOrg(state: 'enabled' | 'locked' | 'hidden', locale: string) {
    render(
      <QueryClientProvider client={new QueryClient()}>
        <IntlProvider locale={locale} messages={messagesFor('en')} timeZone="UTC">
          <Org state={state} />
        </IntlProvider>
      </QueryClientProvider>,
    )
  }

  it.each(['locked', 'hidden'] as const)(
    'switches back to English when the feature is %s, as today',
    async (state) => {
      showOrg(state, 'de')
      await waitFor(() =>
        expect(fetchMock).toHaveBeenCalledWith(
          '/api/v1/accounts/locale',
          expect.objectContaining({ body: JSON.stringify({ locale: 'en' }) }),
        ),
      )
    },
  )

  it('keeps the chosen language while the feature is on', () => {
    showOrg('enabled', 'de')
    expect(fetchMock).not.toHaveBeenCalled()
  })
})

import { act, cleanup, render, screen } from '@testing-library/react'
import { IntlProvider } from 'use-intl'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { messagesFor } from '@/lib/messages'

import { PHOTO_HOLD_MS, shakeCard } from '@/lib/sign-in'

import { AuthLayout } from './auth-layout'

function stubMotion(reduce: boolean) {
  window.matchMedia = (query: string) =>
    ({
      matches: reduce && query.includes('prefers-reduced-motion'),
      media: query,
      addEventListener: () => undefined,
      removeEventListener: () => undefined,
    }) as unknown as MediaQueryList
}

function renderLayout(footer = true) {
  return render(
    <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
      <AuthLayout title="Sign In" footer={footer}>
        <p>form</p>
      </AuthLayout>
    </IntlProvider>,
  )
}

const activePhoto = (container: HTMLElement) =>
  container.querySelector('[data-photo][data-active]')?.getAttribute('data-photo')

afterEach(() => {
  cleanup()
  vi.useRealTimers()
})

describe('AuthLayout', () => {
  it('shows the title, the slogan, the colour logo and the demo link', () => {
    stubMotion(false)
    renderLayout()
    expect(screen.getByRole('heading', { level: 1, name: 'Sign In' })).toBeInTheDocument()
    expect(screen.getByText('Leading ESG Intelligence Platform')).toBeInTheDocument()
    const logos = screen.getAllByAltText('Growlity')
    expect(logos).toHaveLength(1)
    expect(logos[0]).toHaveAttribute('src', '/growlity-logo.svg')
    expect(screen.getByRole('link', { name: 'Request a demo' })).toBeInTheDocument()
  })

  it('leaves the demo link out when asked', () => {
    stubMotion(false)
    renderLayout(false)
    expect(screen.queryByRole('link', { name: 'Request a demo' })).not.toBeInTheDocument()
  })

  it('rotates the photos and loads only the next one ahead', () => {
    vi.useFakeTimers()
    stubMotion(false)
    const { container } = renderLayout()
    expect(activePhoto(container)).toBe('0')
    expect(container.querySelectorAll('[data-photo]')).toHaveLength(2)
    act(() => {
      vi.advanceTimersByTime(PHOTO_HOLD_MS)
    })
    expect(activePhoto(container)).toBe('1')
    expect(container.querySelectorAll('[data-photo]')).toHaveLength(3)
  })

  it('holds the first photo when motion is reduced', () => {
    vi.useFakeTimers()
    stubMotion(true)
    const { container } = renderLayout()
    act(() => {
      vi.advanceTimersByTime(PHOTO_HOLD_MS * 3)
    })
    expect(activePhoto(container)).toBe('0')
    expect(container.querySelectorAll('[data-photo]')).toHaveLength(1)
  })

  it('shakes the card a refused sign-in came from', () => {
    stubMotion(false)
    renderLayout()
    const card = document.querySelector('[data-auth-card]') as HTMLElement
    const animate = vi.fn()
    card.animate = animate
    shakeCard()
    expect(animate).toHaveBeenCalledOnce()
  })

  it('does not shake when motion is reduced', () => {
    stubMotion(true)
    renderLayout()
    const card = document.querySelector('[data-auth-card]') as HTMLElement
    const animate = vi.fn()
    card.animate = animate
    shakeCard()
    expect(animate).not.toHaveBeenCalled()
  })
})

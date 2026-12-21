import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { useState } from 'react'
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest'

import { ExpandingSearch } from './expanding-search'
import { HoldButton } from './hold-button'
import { SwapIcon } from './swap-icon'

beforeAll(() => {
  window.matchMedia = (query: string) =>
    ({
      matches: false,
      media: query,
      addEventListener: () => undefined,
      removeEventListener: () => undefined,
    }) as unknown as MediaQueryList
})

afterEach(() => {
  cleanup()
  vi.useRealTimers()
})

describe('HoldButton', () => {
  it('confirms only after a full hold', () => {
    vi.useFakeTimers({ toFake: ['requestAnimationFrame', 'performance'] })
    const onConfirm = vi.fn()
    render(<HoldButton onConfirm={onConfirm}>Hold to Delete</HoldButton>)
    const button = screen.getByRole('button', { name: 'Hold to Delete' })

    fireEvent.pointerDown(button)
    act(() => {
      vi.advanceTimersByTime(500)
    })
    fireEvent.pointerUp(button)
    act(() => {
      vi.advanceTimersByTime(1000)
    })
    expect(onConfirm).not.toHaveBeenCalled()

    fireEvent.pointerDown(button)
    act(() => {
      vi.advanceTimersByTime(1100)
    })
    expect(onConfirm).toHaveBeenCalledOnce()
  })

  it('holds with the keyboard too', () => {
    vi.useFakeTimers({ toFake: ['requestAnimationFrame', 'performance'] })
    const onConfirm = vi.fn()
    render(<HoldButton onConfirm={onConfirm}>Hold to Delete</HoldButton>)
    const button = screen.getByRole('button', { name: 'Hold to Delete' })
    fireEvent.keyDown(button, { key: 'Enter' })
    act(() => {
      vi.advanceTimersByTime(1100)
    })
    expect(onConfirm).toHaveBeenCalledOnce()
  })

  it('ignores a right-button press and a real mouse click', () => {
    vi.useFakeTimers({ toFake: ['requestAnimationFrame', 'performance'] })
    const onConfirm = vi.fn()
    render(<HoldButton onConfirm={onConfirm}>Hold to Delete</HoldButton>)
    const button = screen.getByRole('button', { name: 'Hold to Delete' })
    fireEvent.pointerDown(button, { button: 2 })
    act(() => {
      vi.advanceTimersByTime(1100)
    })
    fireEvent.click(button, { detail: 1 })
    expect(onConfirm).not.toHaveBeenCalled()
  })

  it('confirms a bare click from assistive tech, but not the click a key release makes', () => {
    vi.useFakeTimers({ toFake: ['requestAnimationFrame', 'performance', 'setTimeout'] })
    const onConfirm = vi.fn()
    render(<HoldButton onConfirm={onConfirm}>Hold to Delete</HoldButton>)
    const button = screen.getByRole('button', { name: 'Hold to Delete' })

    fireEvent.keyDown(button, { key: ' ' })
    fireEvent.keyUp(button, { key: ' ' })
    fireEvent.click(button)
    expect(onConfirm).not.toHaveBeenCalled()

    act(() => {
      vi.advanceTimersByTime(10)
    })
    fireEvent.click(button)
    expect(onConfirm).toHaveBeenCalledOnce()
  })
})

describe('SwapIcon', () => {
  it('shows one icon and hides the other', () => {
    render(<SwapIcon showOn={false} on={<i data-testid="on" />} off={<i data-testid="off" />} />)
    expect(screen.getByTestId('on').parentElement).toHaveClass('opacity-0')
    expect(screen.getByTestId('off').parentElement).not.toHaveClass('opacity-0')
  })
})

describe('ExpandingSearch', () => {
  function Harness({ clearLabel }: { clearLabel?: string }) {
    const [value, setValue] = useState('')
    return (
      <ExpandingSearch
        value={value}
        onChange={setValue}
        label="Search sites"
        clearLabel={clearLabel}
      />
    )
  }

  it('offers a clear button only when asked and only while it holds text', () => {
    render(<Harness clearLabel="Clear search" />)
    fireEvent.click(screen.getByRole('button', { name: 'Search sites' }))
    const box = screen.getByRole('searchbox', { name: 'Search sites' })
    expect(screen.queryByRole('button', { name: 'Clear search' })).not.toBeInTheDocument()
    fireEvent.change(box, { target: { value: 'north' } })
    fireEvent.click(screen.getByRole('button', { name: 'Clear search' }))
    expect(box).toHaveValue('')
    expect(box).toHaveFocus()
  })

  it('opens from the icon, keeps text, and closes on Escape', () => {
    render(<Harness />)
    fireEvent.click(screen.getByRole('button', { name: 'Search sites' }))
    const box = screen.getByRole('searchbox', { name: 'Search sites' })
    fireEvent.change(box, { target: { value: 'north' } })
    expect(box).toHaveValue('north')
    expect(screen.queryByRole('button', { name: 'Search sites' })).not.toBeInTheDocument()
    vi.useFakeTimers({ toFake: ['requestAnimationFrame'] })
    fireEvent.keyDown(box, { key: 'Escape' })
    expect(box).toHaveValue('')
    act(() => {
      vi.advanceTimersByTime(20)
    })
    expect(screen.getByRole('button', { name: 'Search sites' })).toHaveFocus()
  })
})

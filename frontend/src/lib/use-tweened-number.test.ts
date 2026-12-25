// @vitest-environment jsdom
import { act, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'

import { useTweenedNumber } from './use-tweened-number'

let reduce = false
let now = 0
let frames: FrameRequestCallback[] = []

const step = (ms: number) =>
  act(() => {
    now += ms
    const due = frames
    frames = []
    for (const frame of due) frame(now)
  })

beforeEach(() => {
  reduce = false
  now = 0
  frames = []
  vi.stubGlobal('matchMedia', () => ({ matches: reduce }))
  vi.stubGlobal('requestAnimationFrame', (frame: FrameRequestCallback) => frames.push(frame))
  vi.stubGlobal('cancelAnimationFrame', () => {
    frames = []
  })
  vi.spyOn(performance, 'now').mockImplementation(() => now)
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

test('shows the first value at once', () => {
  const { result } = renderHook(() => useTweenedNumber(120))
  expect(result.current).toBe(120)
  expect(frames).toHaveLength(0)
})

test('moves from the old value to the new one and lands on it exactly', () => {
  const { result, rerender } = renderHook(({ value }) => useTweenedNumber(value), {
    initialProps: { value: 100 },
  })
  rerender({ value: 200 })
  expect(result.current).toBe(100)
  step(100)
  expect(result.current).toBeGreaterThan(100)
  expect(result.current).toBeLessThan(200)
  step(1000)
  expect(result.current).toBe(200)
})

test('jumps straight to the new value when motion is reduced', () => {
  reduce = true
  const { result, rerender } = renderHook(({ value }) => useTweenedNumber(value), {
    initialProps: { value: 100 },
  })
  rerender({ value: 200 })
  expect(result.current).toBe(200)
})

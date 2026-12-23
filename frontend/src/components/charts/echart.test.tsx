import { render, waitFor } from '@testing-library/react'
import { afterAll, beforeAll, expect, test, vi } from 'vitest'

import { EChart } from '@/components/charts/echart'

const setOption = vi.fn()
const resize = vi.fn()
const drawing = document.createElement('div')
const init = vi.fn((element: HTMLElement) => {
  element.append(drawing)
  return {
    setOption,
    resize,
    dispose: vi.fn(),
    getDom: () => element,
    getWidth: () => 400,
    getHeight: () => 0,
    getZr: () => ({ flush: vi.fn() }),
  }
})
let boxChanged = () => {}
let fail = true

// The chunk is gone on the first load (a deploy removed it, the network dropped), then back.
vi.mock('./echarts-library', () => ({
  get echarts() {
    if (fail) throw new Error('Failed to fetch dynamically imported module')
    return { init }
  },
}))

beforeAll(() => {
  vi.stubGlobal(
    'ResizeObserver',
    class {
      constructor(callback: () => void) {
        boxChanged = callback
      }
      observe() {}
      disconnect() {}
    },
  )
  vi.stubGlobal('matchMedia', () => ({ matches: false }))
})

afterAll(() => {
  vi.unstubAllGlobals()
})

// Vitest fails the run on an unhandled rejection, so the failed load must be caught.
test('a failed ECharts load is not cached: the next chart loads it again', async () => {
  const first = render(<EChart option={{ series: [] }} label="Scope 1" />)
  await new Promise((resolve) => setTimeout(resolve, 0))
  expect(init).not.toHaveBeenCalled()
  first.unmount()

  fail = false
  render(<EChart option={{ series: [] }} label="Scope 1" />)
  await waitFor(() => expect(init).toHaveBeenCalledTimes(1))
  expect(setOption).toHaveBeenCalledTimes(1)
})

// ADR 0028: a filter change morphs the series in place instead of redrawing them from zero.
test('the first draw replaces the chart; later ones merge and replace the series and legend', async () => {
  setOption.mockClear()
  const view = render(<EChart option={{ series: [{ id: 'total' }] }} label="Scope 1" />)
  await waitFor(() => expect(setOption).toHaveBeenCalledTimes(1))
  expect(setOption.mock.calls[0][1]).toEqual({ notMerge: true })

  view.rerender(<EChart option={{ series: [{ id: 'Q1' }] }} label="Scope 1" />)
  expect(setOption).toHaveBeenCalledTimes(2)
  // The legend is rebuilt too, so a series the reader hid does not stay hidden in a new view.
  expect(setOption.mock.calls[1][1]).toEqual({ replaceMerge: ['series', 'legend'] })
})

test('while its box moves the drawing stretches with it, then redraws once', async () => {
  resize.mockClear()
  init.mockClear()
  const view = render(<EChart option={{ series: [] }} label="Scope 1" />)
  await waitFor(() => expect(init).toHaveBeenCalled())
  const box = view.getByRole('img')
  vi.useFakeTimers()
  for (const width of [440, 480, 500]) {
    Object.defineProperty(box, 'clientWidth', { value: width, configurable: true })
    boxChanged()
    vi.advanceTimersByTime(16)
  }
  expect(drawing.style.transform).toBe('scaleX(1.25)')
  expect(resize).not.toHaveBeenCalled()
  vi.advanceTimersByTime(100)
  expect(drawing.style.transform).toBe('')
  expect(resize).toHaveBeenCalledTimes(1)

  // The size it was drawn at needs no redraw, so an entrance plays to its end.
  Object.defineProperty(box, 'clientWidth', { value: 400, configurable: true })
  boxChanged()
  vi.advanceTimersByTime(100)
  expect(resize).toHaveBeenCalledTimes(1)
  vi.useRealTimers()
})

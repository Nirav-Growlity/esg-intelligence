import { render, waitFor } from '@testing-library/react'
import { afterAll, beforeAll, expect, test, vi } from 'vitest'

import { EChart } from '@/components/charts/echart'

const setOption = vi.fn()
const init = vi.fn(() => ({ setOption, resize: vi.fn(), dispose: vi.fn() }))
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

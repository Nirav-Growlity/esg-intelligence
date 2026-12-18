import { type ReactNode, useEffect } from 'react'

import { loadECharts } from '@/components/charts/load-echarts'

declare global {
  interface Window {
    reportReady?: boolean
  }
}

const frame = () => new Promise<void>((resolve) => requestAnimationFrame(() => resolve()))

/** Sets `window.reportReady`, Gotenberg's signal to print, once the fonts are in and the charts
 * have drawn. Effects run children first, so every chart has asked for ECharts before this one
 * does, and each draws as the library resolves, ahead of the wait here. */
export function Ready({ children }: { children: ReactNode }) {
  useEffect(() => {
    void (async () => {
      await loadECharts()
      await document.fonts.ready
      await frame()
      await frame()
      window.reportReady = true
    })()
  }, [])
  return children
}

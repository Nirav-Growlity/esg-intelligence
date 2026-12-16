import { type ReactNode, useEffect } from 'react'

declare global {
  interface Window {
    reportReady?: boolean
  }
}

const frame = () => new Promise<void>((resolve) => requestAnimationFrame(() => resolve()))

/** Sets `window.reportReady`, Gotenberg's signal to print, once the fonts are in and the charts
 * have drawn. Effects run children first, so every chart has its option when this one runs. */
export function Ready({ children }: { children: ReactNode }) {
  useEffect(() => {
    void (async () => {
      await document.fonts.ready
      await frame()
      await frame()
      window.reportReady = true
    })()
  }, [])
  return children
}

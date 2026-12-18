type ECharts = typeof import('echarts/core')

let library: Promise<ECharts> | undefined

/** ECharts in its own chunk (`echarts-library.ts`), fetched once by the first chart, so the
 * dashboard's filters and totals don't wait on it. A failed fetch (a deploy removed the chunk,
 * the network dropped) is forgotten, so the next chart tries again. The print bundle swaps
 * this module for `print/load-echarts.ts` (`vite.print.config.ts`). */
export function loadECharts(): Promise<ECharts> {
  library ??= import('./echarts-library')
    .then((module) => module.echarts)
    .catch((error: unknown) => {
      library = undefined
      throw error
    })
  return library
}

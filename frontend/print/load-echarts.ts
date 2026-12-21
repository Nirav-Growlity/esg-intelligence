import { echarts } from '@/components/charts/echarts-library'

/** The print page is one inlined script (ADR 0022), so ECharts comes in statically: a lazy
 * import there leaves Vite's preload placeholder unresolved and the page never draws. */
export const loadECharts = () => Promise.resolve(echarts)

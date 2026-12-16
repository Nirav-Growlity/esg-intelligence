import { BarChart, LineChart, PieChart } from 'echarts/charts'
import {
  GraphicComponent,
  GridComponent,
  LegendComponent,
  TitleComponent,
  TooltipComponent,
} from 'echarts/components'
import * as echarts from 'echarts/core'
import type { EChartsCoreOption } from 'echarts/core'
import { SVGRenderer } from 'echarts/renderers'
import { useEffect, useRef } from 'react'

import { cn } from '@/lib/utils'

// Only what the screens draw, so the bundle stays small. SVG, the renderer the server-side
// report images (M8) use too.
echarts.use([
  BarChart,
  LineChart,
  PieChart,
  GraphicComponent,
  GridComponent,
  LegendComponent,
  TitleComponent,
  TooltipComponent,
  SVGRenderer,
])

const reducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches

/** One ECharts instance, sized by its box. The option is replaced whole on every change; the
 * builders in `lib/dashboard/charts.ts` carry the theme. */
export function EChart({
  option,
  label,
  className,
}: {
  option: EChartsCoreOption
  /** What the chart shows, for screen readers; the numbers are in tooltips and lists. */
  label: string
  className?: string
}) {
  const ref = useRef<HTMLDivElement>(null)
  const chart = useRef<echarts.ECharts | null>(null)

  useEffect(() => {
    const element = ref.current
    if (!element) return
    const instance = echarts.init(element, null, { renderer: 'svg' })
    chart.current = instance
    const observer = new ResizeObserver(() => instance.resize())
    observer.observe(element)
    return () => {
      observer.disconnect()
      instance.dispose()
      chart.current = null
    }
  }, [])

  useEffect(() => {
    chart.current?.setOption(
      { animation: !reducedMotion(), animationDuration: 400, ...option },
      { notMerge: true },
    )
  }, [option])

  return <div ref={ref} role="img" aria-label={label} className={cn('w-full', className)} />
}

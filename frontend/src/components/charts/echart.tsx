import type { EChartsCoreOption, EChartsType } from 'echarts/core'
import { useEffect, useRef } from 'react'

import { loadECharts } from '@/components/charts/load-echarts'
import { cn } from '@/lib/utils'

const reducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches

const apply = (instance: EChartsType, option: EChartsCoreOption) =>
  instance.setOption(
    { animation: !reducedMotion(), animationDuration: 400, ...option },
    { notMerge: true },
  )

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
  const chart = useRef<EChartsType | null>(null)
  // The option the chart draws once the library arrives.
  const latest = useRef(option)

  useEffect(() => {
    const element = ref.current
    if (!element) return
    let disposed = false
    let observer: ResizeObserver | undefined
    loadECharts().then(
      (echarts) => {
        if (disposed) return
        const instance = echarts.init(element, null, { renderer: 'svg' })
        chart.current = instance
        apply(instance, latest.current)
        observer = new ResizeObserver(() => instance.resize())
        observer.observe(element)
      },
      // The box stays empty; the chart's next mount fetches the library again.
      () => undefined,
    )
    return () => {
      disposed = true
      observer?.disconnect()
      chart.current?.dispose()
      chart.current = null
    }
  }, [])

  useEffect(() => {
    latest.current = option
    if (chart.current) apply(chart.current, option)
  }, [option])

  return <div ref={ref} role="img" aria-label={label} className={cn('w-full', className)} />
}

import type { EChartsCoreOption, EChartsType } from 'echarts/core'
import { useEffect, useRef } from 'react'

import { loadECharts } from '@/components/charts/load-echarts'
import { cn } from '@/lib/utils'

const reducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches

const motion = () => ({
  animation: !reducedMotion(),
  animationDuration: 400,
  animationEasing: 'cubicOut' as const,
  animationDurationUpdate: 450,
  animationEasingUpdate: 'quinticOut' as const,
})

/** The first draw replaces everything. Later ones merge, replacing the series list and the legend
 * (so a series the reader hid shows again in a new view), so a series that keeps its id morphs
 * from its old values to its new ones (ADR 0028). */
const apply = (instance: EChartsType, option: EChartsCoreOption, first: boolean) =>
  instance.setOption(
    { ...motion(), ...option },
    first ? { notMerge: true } : { replaceMerge: ['series', 'legend'] },
  )

// A redraw takes several frames' time, so while the box is moving (the sidebar sliding, the window
// being dragged) the drawing only stretches with it, and it redraws once the box holds still.
const SETTLE_MS = 80

/** One ECharts instance, sized by its box. The builders in `lib/dashboard/charts.ts` carry the
 * theme and set every key they use, so a merge leaves nothing of the previous option behind. */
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
    let settled: number | undefined
    loadECharts().then(
      (echarts) => {
        if (disposed) return
        const instance = echarts.init(element, null, { renderer: 'svg' })
        chart.current = instance
        apply(instance, latest.current, true)
        observer = new ResizeObserver(() => {
          clearTimeout(settled)
          const drawing = instance.getDom().firstElementChild as HTMLElement | null
          const width = instance.getWidth()
          // The observer also reports the size the chart was just drawn at, and a redraw there
          // would cut its entrance short.
          if (element.clientWidth === width && element.clientHeight === instance.getHeight()) {
            if (drawing) drawing.style.transform = ''
            return
          }
          if (drawing && width) {
            drawing.style.transform = `scaleX(${element.clientWidth / width})`
          }
          settled = window.setTimeout(() => {
            if (drawing) drawing.style.transform = ''
            instance.resize()
            // Drawn before the next paint, so the old size never shows unstretched.
            instance.getZr().flush()
          }, SETTLE_MS)
        })
        observer.observe(element)
      },
      // The box stays empty; the chart's next mount fetches the library again.
      () => undefined,
    )
    return () => {
      disposed = true
      observer?.disconnect()
      clearTimeout(settled)
      chart.current?.dispose()
      chart.current = null
    }
  }, [])

  useEffect(() => {
    latest.current = option
    if (chart.current) apply(chart.current, option, false)
  }, [option])

  return (
    <div
      ref={ref}
      role="img"
      aria-label={label}
      className={cn('w-full *:origin-left', className)}
    />
  )
}

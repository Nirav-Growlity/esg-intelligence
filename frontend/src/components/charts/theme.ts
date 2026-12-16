/** The chart theme (ADR 0002 A6): surfaces and inks read from the design tokens in index.css, so
 * charts follow light and dark like the rest of the page. */
import { useEffect, useState } from 'react'

export type ChartMode = 'light' | 'dark'

export interface ChartTheme {
  mode: ChartMode
  font: string
  surface: string
  ink: string
  mutedInk: string
  grid: string
  axis: string
  tooltip: { background: string; border: string; ink: string }
  /** Categorical slots, assigned in this order and never cycled. */
  series: readonly string[]
  /** The "Other" slice. */
  other: string
  /** The ring drawn when there is nothing to show. */
  empty: string
}

// Brand blue, orange and green first (index.css `--chart-1`, `--chart-5`, `--chart-2`), then
// five more hues. Each order clears the dataviz validator's adjacent-pair checks (CVD ΔE ≥ 8,
// normal-vision ≥ 15) on its own surface; the dark steps are lowered into the dark band, which
// the light tokens' orange, green and yellow fall outside.
const SERIES: Record<ChartMode, readonly string[]> = {
  light: ['#4186f3', '#ff6633', '#3eac5c', '#7c5ce0', '#d9a000', '#df1a83', '#1a96c8', '#a0522d'],
  dark: ['#4186f3', '#ef6a2a', '#1fa070', '#9887ef', '#c99400', '#e24d8b', '#1e9fd0', '#b8703f'],
}

const FALLBACK: Record<ChartMode, Record<string, string>> = {
  light: {
    '--card': '#ffffff',
    '--foreground': '#18181b',
    '--muted-foreground': '#63636e',
    '--border': '#e6e7ea',
    '--popover': '#ffffff',
    '--popover-foreground': '#18181b',
    '--muted': '#f1f2f4',
  },
  dark: {
    '--card': '#15171c',
    '--foreground': '#ececef',
    '--muted-foreground': '#9a9aa5',
    '--border': '#262830',
    '--popover': '#15171c',
    '--popover-foreground': '#ececef',
    '--muted': '#1d2027',
  },
}

export function readChartTheme(root: HTMLElement = document.documentElement): ChartTheme {
  const mode: ChartMode = root.classList.contains('dark') ? 'dark' : 'light'
  const styles = getComputedStyle(root)
  const token = (name: string) => styles.getPropertyValue(name).trim() || FALLBACK[mode][name]
  const border = token('--border')
  return {
    mode,
    font: getComputedStyle(document.body).fontFamily || 'Helvetica, Arial, sans-serif',
    surface: token('--card'),
    ink: token('--foreground'),
    mutedInk: token('--muted-foreground'),
    grid: border,
    axis: mode === 'dark' ? '#3a3d47' : '#c9cbd1',
    tooltip: {
      background: token('--popover'),
      border,
      ink: token('--popover-foreground'),
    },
    series: SERIES[mode],
    other: mode === 'dark' ? '#6b6e7a' : '#9c9ea8',
    empty: token('--muted'),
  }
}

/** The theme for the current mode; re-read when the `dark` class on <html> changes. */
export function useChartTheme(): ChartTheme {
  const [theme, setTheme] = useState(readChartTheme)
  useEffect(() => {
    const root = document.documentElement
    const observer = new MutationObserver(() => {
      setTheme((previous) => {
        const next = readChartTheme(root)
        return next.mode === previous.mode ? previous : next
      })
    })
    observer.observe(root, { attributes: true, attributeFilter: ['class'] })
    return () => observer.disconnect()
  }, [])
  return theme
}

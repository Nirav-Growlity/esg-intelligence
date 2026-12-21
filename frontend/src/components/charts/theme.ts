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
  /** The largest series or slice: brand blue (ADR 0028). */
  lead: string
  /** The rest, by size: neutral steps from strong to faint, never cycled. */
  steps: readonly string[]
  /** The "Other" slice, fainter than every step. */
  other: string
  /** The ring drawn when there is nothing to show. */
  empty: string
  /** Each scope's own hue, wherever that scope is drawn (ADR 0031). */
  scopes: ScopeColors
}

export interface ScopeColors {
  scope1: string
  scope2: string
  scope3: string
}

// ADR 0031: amber, sky and violet, checked with the dataviz validator against each mode's card
// surface (lightness band, chroma, colour-blind separation, contrast).
const SCOPES: Record<ChartMode, ScopeColors> = {
  light: { scope1: '#d97706', scope2: '#0284c7', scope3: '#7c3aed' },
  dark: { scope1: '#d98a0b', scope2: '#0ea5e9', scope3: '#8b5cf6' },
}

/** The theme with a scope's hue as the lead, so inside that scope's charts the largest series
 * leads in the scope's colour and the rest keep the neutral steps (ADR 0031 on ADR 0028 D1). */
export function scopeTheme(theme: ChartTheme, scope: keyof ScopeColors): ChartTheme {
  return { ...theme, lead: theme.scopes[scope] }
}

// ADR 0028: one accent per chart. The largest series takes brand blue; the others step down a
// neutral ramp tinted like the page, so the eye lands on what drives the footprint. Adjacent
// steps sit about 8 % apart in lightness, slices are split by the surface colour and the table
// beside each donut names them, so they stay apart without hue.
const STEPS: Record<ChartMode, readonly string[]> = {
  light: ['#41454f', '#575b66', '#6d717c', '#838792', '#989ca6', '#abaeb7', '#bcbfc7'],
  dark: ['#c3c6cf', '#a9acb7', '#90939f', '#7a7d89', '#666975', '#575a65', '#4b4e58'],
}

const FALLBACK: Record<ChartMode, Record<string, string>> = {
  light: {
    '--primary': '#4186f3',
    '--card': '#ffffff',
    '--foreground': '#17181c',
    '--muted-foreground': '#5f6270',
    '--border': '#e7e8ec',
    '--popover': '#ffffff',
    '--popover-foreground': '#17181c',
    '--muted': '#f3f4f6',
  },
  dark: {
    '--primary': '#4186f3',
    '--card': '#131419',
    '--foreground': '#ececef',
    '--muted-foreground': '#9c9eaa',
    '--border': '#24262e',
    '--popover': '#18191f',
    '--popover-foreground': '#ececef',
    '--muted': '#1c1d24',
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
    lead: token('--primary'),
    steps: STEPS[mode],
    other: mode === 'dark' ? '#40424b' : '#cbcdd3',
    empty: token('--muted'),
    scopes: SCOPES[mode],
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

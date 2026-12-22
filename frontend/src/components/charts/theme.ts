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
  /** The rest, by size: a hue each, never cycled (ADR 0031). */
  steps: readonly string[]
  /** A series past the last step. */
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
 * leads in the scope's colour and the rest take a hue each (ADR 0031). */
export function scopeTheme(theme: ChartTheme, scope: keyof ScopeColors): ChartTheme {
  return { ...theme, lead: theme.scopes[scope] }
}

// ADR 0031: a hue for every question and category after the largest, enough for the 15 GHG
// Protocol categories. The order keeps neighbours apart for colour-blind readers, after Scope 3's
// violet and, for the first two, beside each scope's hue (dataviz validator, both card surfaces):
// re-run it before changing one.
const STEPS: Record<ChartMode, readonly string[]> = {
  light: [
    '#059669',
    '#4f46e5',
    '#5f8f0a',
    '#db2777',
    '#b58100',
    '#e0476b',
    '#c026d3',
    '#dd5a16',
    '#0d9488',
    '#a0522d',
    '#0891b2',
    '#d9363e',
    '#257de0',
    '#2f8a1f',
  ],
  dark: [
    '#10b07a',
    '#6366f1',
    '#72a814',
    '#ec4899',
    '#c78f00',
    '#f2607a',
    '#d946ef',
    '#ee6a14',
    '#10a394',
    '#b8754a',
    '#08a2c0',
    '#ef4444',
    '#338ced',
    '#3eac5c',
  ],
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

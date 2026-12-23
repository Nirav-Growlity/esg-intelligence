import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from '@tanstack/react-router'
import {
  cleanup,
  configure,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from '@testing-library/react'
import { type ReactNode, Suspense } from 'react'
import { IntlProvider } from 'use-intl'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import type { EnergyAnalyticsOut, ScopeSummary } from '@/api/generated/model'
import { resolveFilters } from '@/lib/dashboard/filters'
import { messagesFor } from '@/lib/messages'
import { routeTree } from '@/routeTree.gen'

import { QuestionList } from '../scope-nav'
import { EnergyAnalyticsPage } from './energy-analytics'
import { ScopeSummaryPage } from './scope-summary'

// jsdom has no layout to draw a chart in; its series stand in for the drawing.
vi.mock('@/components/charts/echart', () => ({
  EChart: ({ label, option }: { label: string; option: { series: { name?: string }[] } }) => (
    <div role="img" aria-label={label}>
      {option.series.map((series) => series.name).join(', ')}
    </div>
  ),
}))

// The first page to open loads the most, which a busy machine takes over a second for.
configure({ asyncUtilTimeout: 5000 })

const cells = (value: string) => Array.from({ length: 12 }, (_, i) => (i === 0 ? value : '0'))
const category = (code: string, emission: string, sources: string[] = []) => ({
  code,
  emission,
  entryCount: 1,
  methods: [],
  sources: sources.map((name) => ({ name, emission: '1' })),
})

const SCOPE_2: ScopeSummary = {
  siteName: 'Plant',
  window: { fromYear: 2026, fromMonth: 1, toYear: 2026, toMonth: 12 },
  total: '200',
  previous: {
    total: '100',
    window: { fromYear: 2025, fromMonth: 1, toYear: 2025, toMonth: 12 },
  },
  progress: { answered: 2, total: 3 },
  categories: [
    category('Q4', '150', ['Grid', 'Diesel generator']),
    category('Q5', '50'),
    category('Q19', '20'),
  ],
  years: [
    {
      year: 2026,
      total: cells('200'),
      monthly: { Q4: cells('150'), Q5: cells('50'), Q19: cells('20') },
    },
  ],
}

const NO_ENERGY: EnergyAnalyticsOut = {
  siteName: 'Plant',
  month: 5,
  year: 2026,
  totalNet: '0',
  totalGross: '0',
  nonRenewable: '0',
  fuelCombustion: '0',
  purchasedEnergy: '0',
  renewable: '0',
  renewableElectricity: '0',
  renewableFuels: '0',
  customValues: false,
  fuels: [],
}

// A key without a state counts as hidden, and so does everything under it.
const ALL_ON = Object.fromEntries(
  [
    'ghg',
    'ghg.scope1',
    'ghg.scope2',
    'ghg.scope3',
    'ghg.scope3.defra',
    'ghg.scope3.protocol',
    'dashboards',
    'dashboards.environment',
    'dashboards.environment.energy',
  ].map((key) => [key, 'enabled']),
)
let features: Record<string, string>
let energy: EnergyAnalyticsOut
let refusal: { status: number; title: string; detail: string } | null

const answer = (url: string): unknown => {
  if (url.includes('/scope-summary')) return SCOPE_2
  if (url.includes('/energy-analytics')) return energy
  if (url.includes('/sites')) return { items: [{ id: 's1', name: 'Plant' }] }
  if (url.includes('/ghg/questions')) {
    return { questions: [], progress: { answered: 1, total: 3 } }
  }
  if (url.includes('/features')) return { states: features }
  if (url.includes('/session')) return { org: { id: 'o1' }, staff: null, impersonation: null }
  return {}
}

beforeEach(() => {
  features = ALL_ON
  energy = NO_ENERGY
  refusal = null
  // jsdom has no scrolling of its own.
  Element.prototype.scrollTo = () => {}
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string) =>
      Promise.resolve(
        refusal && url.includes('/scope-summary')
          ? Response.json(refusal, {
              status: refusal.status,
              headers: { 'content-type': 'application/problem+json' },
            })
          : Response.json(answer(url)),
      ),
    ),
  )
  vi.stubGlobal(
    'ResizeObserver',
    class {
      observe() {}
      disconnect() {}
      unobserve() {}
    },
  )
  vi.stubGlobal(
    'matchMedia',
    vi.fn(() => ({ matches: true, addEventListener: () => {}, removeEventListener: () => {} })),
  )
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

function show(page: ReactNode) {
  const router = createRouter({
    routeTree: createRootRoute({ component: () => <Suspense>{page}</Suspense> }),
    history: createMemoryHistory({ initialEntries: ['/'] }),
  })
  render(
    <QueryClientProvider
      client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
    >
      <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
        <RouterProvider router={router as never} />
      </IntlProvider>
    </QueryClientProvider>,
  )
  return router
}

const entry = { month: 5, year: 2026 }

describe('the summary addresses', () => {
  const router = createRouter({ routeTree, context: { queryClient: new QueryClient() } })
  const routeOf = (path: string) => String(router.getMatchedRoutes(path)[0].at(-1)?.fullPath)

  it('reach their own page beside the question and methodology routes', () => {
    const scopeSummary = '/ghg-emission/$siteId/$scopeSlug/summary'
    expect(routeOf('/ghg-emission/s1/scope-1/summary')).toBe(scopeSummary)
    expect(routeOf('/ghg-emission/s1/scope-3/summary')).toBe(scopeSummary)
    expect(routeOf('/ghg-emission/s1/scope-3-ghg/summary')).toBe(scopeSummary)
    expect(routeOf('/ghg-emission/s1/summary')).toBe('/ghg-emission/$siteId/summary')
    expect(routeOf('/ghg-emission/s1/energy')).toBe('/ghg-emission/$siteId/energy')
    expect(routeOf('/ghg-emission/s1/scope-3/capital-goods')).toBe(
      '/ghg-emission/$siteId/$scopeSlug/$categorySlug',
    )
  })
})

describe('the question list', () => {
  it('leads to the open scope’s summary, the energy page and the site summary', async () => {
    show(<QuestionList siteId="s1" page={{ kind: 'question', step: { code: 'Q4' } }} {...entry} />)
    const summary = await screen.findByRole('link', { name: 'Summary' })
    expect(summary).toHaveAttribute(
      'href',
      '/ghg-emission/s1/scope-2/summary?year=2026&entryMonth=5&entryYear=2026',
    )
    expect(screen.getByRole('link', { name: 'Energy Analytics' })).toHaveAttribute(
      'href',
      expect.stringContaining('/ghg-emission/s1/energy?'),
    )
    expect(screen.getByRole('link', { name: 'Site Summary' })).toHaveAttribute(
      'href',
      '/ghg-emission/s1/summary?year=2026&entryMonth=5&entryYear=2026',
    )
  })

  it('marks the summary that is open and no question', async () => {
    show(
      <QuestionList
        siteId="s1"
        page={{ kind: 'scope', scope: '2' }}
        filters={resolveFilters({ year: '2024-25' })}
        {...entry}
      />,
    )
    const summary = await screen.findByRole('link', { name: 'Summary' })
    expect(summary).toHaveAttribute('aria-current', 'page')
    expect(screen.getAllByRole('link', { current: 'page' })).toEqual([summary])
  })
})

describe('the Energy Analytics row', () => {
  const feature = 'dashboards.environment.energy'
  const list = <QuestionList siteId="s1" page={{ kind: 'site' }} {...entry} />

  it('is gone when the feature is hidden', async () => {
    features = { ...ALL_ON, [feature]: 'hidden' }
    show(list)
    expect(await screen.findByRole('link', { name: 'Site Summary' })).toBeVisible()
    await screen.findByRole('button', { name: /Scope 2/ })
    expect(screen.queryByText('Energy Analytics')).not.toBeInTheDocument()
  })

  it('opens nothing when the feature is locked', async () => {
    features = { ...ALL_ON, [feature]: 'locked' }
    show(list)
    expect(await screen.findByRole('button', { name: 'Energy Analytics' })).toBeVisible()
    expect(screen.queryByRole('link', { name: 'Energy Analytics' })).not.toBeInTheDocument()
  })
})

describe('a scope summary', () => {
  const page = (
    <ScopeSummaryPage
      siteId="s1"
      scope="2"
      filters={resolveFilters({ year: 2026 })}
      entry={entry}
    />
  )

  it('shows the total, its change, the largest source and what is answered', async () => {
    show(page)
    expect(await screen.findByRole('heading', { name: 'Scope 2 Emissions' })).toBeVisible()
    expect((await screen.findByText('+100.0%')).closest('p')).toHaveTextContent('vs 2025')
    expect(screen.getByText('75.0% of Scope 2')).toBeVisible()
    expect(screen.getByText('/ 3')).toBeVisible()
    expect(screen.getByText('67%')).toBeVisible()
    expect(screen.getByText('2 of 3')).toBeVisible()
  })

  it('opens a source in place and turns the order around', async () => {
    show(page)
    const electricity = await screen.findByRole('button', { name: /Purchased Electricity.*TCO2Eq/ })
    expect(screen.queryByText('Diesel generator')).not.toBeInTheDocument()
    fireEvent.click(electricity)
    expect(await screen.findByText('Diesel generator')).toBeVisible()

    const names = () =>
      within(electricity.closest('ul') as HTMLElement)
        .getAllByRole('listitem')
        .map((item) => item.textContent)
        .filter((text) => /Purchased|Renewable/.test(text))
    expect(names()[0]).toMatch(/Purchased Electricity/)
    fireEvent.click(screen.getByRole('button', { name: 'Order: Highest' }))
    expect(names()[0]).toMatch(/Renewable Electricity Generation/)
  })

  it('lists a code the app has no name for by the code', async () => {
    const { categories } = SCOPE_2
    SCOPE_2.categories = [...categories, category('Q99', '1')]
    show(page)
    const table = await screen.findByRole('table')
    SCOPE_2.categories = categories
    expect(within(table).getByRole('row', { name: /^Q99 / })).toBeVisible()
  })

  it('says a site is not theirs, and sends a feature switched off since to its own page', async () => {
    refusal = { status: 403, title: 'Forbidden', detail: 'Site access denied' }
    const router = show(page)
    expect(await screen.findByText('Forbidden Access')).toBeVisible()
    expect(router.state.location.pathname).toBe('/')
    cleanup()
    refusal = { ...refusal, detail: 'Feature unavailable' }
    const other = show(page)
    await waitFor(() => expect(other.state.location.pathname).toBe('/feature-unavailable'))
  })

  it('takes a category out of the trend and puts it back', async () => {
    show(page)
    const chart = await screen.findByRole('img', { name: /Scope 2 Emissions Trend/ })
    const steam = screen.getByRole('button', { name: 'Purchased Heat and Steam', pressed: true })
    expect(chart).toHaveTextContent('Purchased Heat and Steam')
    fireEvent.click(steam)
    expect(steam).toHaveAttribute('aria-pressed', 'false')
    expect(chart).not.toHaveTextContent('Purchased Heat and Steam')
    expect(chart).toHaveTextContent('Purchased Electricity')
    fireEvent.click(steam)
    expect(chart).toHaveTextContent('Purchased Heat and Steam')
  })

  it('lists the avoided emission and keeps it out of the total', async () => {
    show(page)
    const table = await screen.findByRole('table')
    const avoided = within(table).getByRole('row', { name: /Avoided/ })
    expect(avoided).toHaveTextContent('20.00')
    expect(avoided).toHaveTextContent('10.00%')
    expect(within(table).getByRole('row', { name: /Total Gross Scope/ })).toHaveTextContent(
      '200.00',
    )
  })

  it('narrows the inventory by name or code, and says when nothing matches', async () => {
    show(page)
    const table = await screen.findByRole('table')
    fireEvent.click(screen.getByRole('button', { name: 'Filter categories' }))
    const filter = screen.getByRole('searchbox', { name: 'Filter categories' })
    fireEvent.change(filter, { target: { value: 'q5' } })
    expect(within(table).queryByText('Purchased Electricity')).not.toBeInTheDocument()
    expect(within(table).getByText('Purchased Heat and Steam')).toBeVisible()
    fireEvent.change(filter, { target: { value: 'nothing like it' } })
    expect(within(table).getByText('No categories match your filter')).toBeVisible()
  })
})

describe('Energy Analytics', () => {
  it('says so when the month has no energy', async () => {
    show(<EnergyAnalyticsPage siteId="s1" {...entry} />)
    expect(await screen.findByText('No energy data available for this period')).toBeVisible()
    expect(screen.getByRole('link', { name: 'CV Settings' })).toHaveAttribute(
      'href',
      expect.stringContaining('/ghg-emission/s1/calorific-values?'),
    )
  })

  it('marks the CV Settings of a site that has values of its own', async () => {
    energy = { ...NO_ENERGY, customValues: true }
    show(<EnergyAnalyticsPage siteId="s1" {...entry} />)
    expect(await screen.findByRole('link', { name: /CV Settings\s*Custom/ })).toBeVisible()
  })
})

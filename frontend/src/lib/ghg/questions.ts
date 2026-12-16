import { effectiveState, type FeatureStates } from '@/lib/access'

/** The DEFRA questions Q1 to Q19 and the GHG Protocol categories C1 to C15 as
 * `backend/ghg/questions.py` holds them: scope, slug, feature and order. Names and titles are
 * messages (`ghg.questions.<code>`). */

export type Scope = '1' | '2' | '3'
/** A scope as the menu and the scope questions API know it; `3-ghg` is Scope 3 by the GHG
 * Protocol. */
export type ScopeKey = Scope | '3-ghg'

export interface Question {
  code: string
  scope: Scope
  slug: string
}

export const QUESTIONS: readonly Question[] = [
  { code: 'Q1', scope: '1', slug: 'stationary-combustion' },
  { code: 'Q2', scope: '1', slug: 'mobile-combustion' },
  { code: 'Q3', scope: '1', slug: 'process-fugitive-emissions' },
  { code: 'Q4', scope: '2', slug: 'purchased-electricity' },
  { code: 'Q5', scope: '2', slug: 'purchased-steam-heat-cooling' },
  { code: 'Q6', scope: '3', slug: 'purchased-goods-services' },
  { code: 'Q7', scope: '3', slug: 'capital-goods' },
  { code: 'Q8', scope: '3', slug: 'purchased-goods-materials' },
  { code: 'Q9', scope: '3', slug: 'upstream-transportation-distribution' },
  { code: 'Q10', scope: '3', slug: 'waste-generated-operations' },
  { code: 'Q11', scope: '3', slug: 'business-travel' },
  { code: 'Q12', scope: '3', slug: 'employee-commuting' },
  { code: 'Q13', scope: '3', slug: 'upstream-freight-transport' },
  { code: 'Q14', scope: '3', slug: 'downstream-transportation-distribution' },
  { code: 'Q15', scope: '3', slug: 'processing-sold-products' },
  { code: 'Q16', scope: '3', slug: 'use-of-sold-products' },
  { code: 'Q17', scope: '3', slug: 'end-of-life-treatment' },
  { code: 'Q18', scope: '3', slug: 'downstream-freight-transport' },
  { code: 'Q19', scope: '2', slug: 'renewable-avoided-emissions' },
]

export interface Category {
  code: string
  slug: string
  /** The order Previous, Next and Skip walk (GHG_PROTOCOL_METHODOLOGIES). The menu lists the
   * form's own options instead, so a few differ (C4, C7, C9, C11, C12, C14, C15). */
  methodologies: readonly string[]
}

export const CATEGORIES: readonly Category[] = [
  {
    code: 'C1',
    slug: 'purchased-goods-services',
    methodologies: [
      'average_data_method',
      'spend_based_method',
      'supplier_specific_method',
      'hybrid_method',
    ],
  },
  {
    code: 'C2',
    slug: 'capital-goods',
    methodologies: [
      'average_product_based_method',
      'average_spend_based_method',
      'supplier_specific_method',
      'hybrid_method',
    ],
  },
  {
    code: 'C3',
    slug: 'fuel-energy-activities',
    methodologies: ['average_data_method', 'supplier_specific_method'],
  },
  {
    code: 'C4',
    slug: 'upstream-transportation-distribution',
    methodologies: ['distance_based_method', 'spend_based_method', 'fuel_based_method'],
  },
  {
    code: 'C5',
    slug: 'waste-generated-in-operations',
    methodologies: [
      'waste_type_specific_method',
      'supplier_specific_method',
      'average_data_method',
    ],
  },
  {
    code: 'C6',
    slug: 'business-travel',
    methodologies: ['distance_based_method', 'spend_based_method', 'fuel_based_method'],
  },
  {
    code: 'C7',
    slug: 'employee-commuting',
    methodologies: [
      'distance_based_method',
      'spend_based_method',
      'fuel_based_method',
      'average_data_method',
    ],
  },
  {
    code: 'C8',
    slug: 'upstream-leased-assets',
    methodologies: ['asset_specific_method', 'lesor_specific_method', 'average_data_method'],
  },
  {
    code: 'C9',
    slug: 'downstream-transportation-distribution',
    methodologies: ['distance_based_method', 'spend_based_method', 'fuel_based_method'],
  },
  {
    code: 'C10',
    slug: 'processing-of-sold-products',
    methodologies: ['site_specific_method', 'average_data_method'],
  },
  {
    code: 'C11',
    slug: 'use-of-sold-products',
    methodologies: ['site_specific_method', 'average_data_method'],
  },
  {
    code: 'C12',
    slug: 'end-of-life-treatment',
    methodologies: ['waste_type_specific_method', 'average_data_method'],
  },
  {
    code: 'C13',
    slug: 'downstream-leased-assets',
    methodologies: ['asset_specific_method', 'lesor_specific_method', 'average_data_method'],
  },
  {
    code: 'C14',
    slug: 'franchises',
    methodologies: ['franchise_specific_method', 'average_data_method'],
  },
  {
    code: 'C15',
    slug: 'investments',
    methodologies: ['investment_specific_method', 'average_data_method'],
  },
]

const BY_CODE = new Map(QUESTIONS.map((q) => [q.code, q]))
const CATEGORY_BY_CODE = new Map(CATEGORIES.map((c) => [c.code, c]))

export const isProtocol = (code: string) => /^C\d+$/i.test(code)

// Legacy scope-3 slugs still map to a question (ghg-slug-resolver.ts:100).
const LEGACY_SLUGS: Record<string, string> = {
  'fuel-energy-related-activities': 'Q8',
  'upstream-leased-assets': 'Q13',
  'downstream-leased-assets': 'Q18',
}

// An unknown slug falls back by scope: scope-2 to Q4, scope-3 to Q6, anything else to Q1.
const FALLBACK_BY_SCOPE: Record<string, string> = { 'scope-2': 'Q4', 'scope-3': 'Q6' }

export function question(code: string): Question {
  const found = BY_CODE.get(code)
  if (!found) throw new Error(`Unknown question ${code}`)
  return found
}

export function category(code: string): Category {
  const found = CATEGORY_BY_CODE.get(code)
  if (!found) throw new Error(`Unknown category ${code}`)
  return found
}

export const scopeSlug = (scope: Scope) => `scope-${scope}`

/** `ghgSlugToQuesCode`, both slugs in any case: the scope's DEFRA question, a legacy scope-3
 * slug, then a GHG Protocol category under any scope (`/scope-1/investments` opens C15), then
 * the scope's fallback question. */
export function fromSlugs(scopeSlugValue: string, categorySlug: string): Question | Category {
  const scopeLower = scopeSlugValue.toLowerCase()
  const slug = categorySlug.toLowerCase()
  if (scopeLower === 'scope-3' && slug in LEGACY_SLUGS) return question(LEGACY_SLUGS[slug])
  const match = QUESTIONS.find((q) => scopeSlug(q.scope) === scopeLower && q.slug === slug)
  if (match) return match
  const protocol = CATEGORIES.find((c) => c.slug === slug)
  if (protocol) return protocol
  return question(FALLBACK_BY_SCOPE[scopeLower] ?? 'Q1')
}

/** `ghgProtocolSlugToQuesCode`: an unknown slug falls back to C1. */
export function categoryFromSlug(categorySlug: string): Category {
  const slug = categorySlug.toLowerCase()
  return CATEGORIES.find((c) => c.slug === slug) ?? CATEGORIES[0]
}

// slugToMethodology's short forms (ghg-slug-resolver.ts:121-138).
const SHORT_METHODS: Record<string, string> = {
  'supplier-specific': 'supplier_specific_method',
  'average-data': 'average_data_method',
  'spend-based': 'spend_based_method',
  hybrid: 'hybrid_method',
  'distance-based': 'distance_based_method',
  'fuel-based': 'fuel_based_method',
  'site-specific': 'site_specific_method',
  'waste-type-specific': 'waste_type_specific_method',
  'asset-specific': 'asset_specific_method',
}

/** `slugToMethodology`: a short form, else the slug with `-` read as `_`. */
export function methodologyFromSlug(slug: string): string {
  const clean = slug.trim().toLowerCase()
  return SHORT_METHODS[clean] ?? clean.replace(/-/g, '_')
}

/** `methodologyToSlug`. */
export const methodologySlug = (methodology: string) =>
  methodology
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')

/** The DEFRA questions of a scope in today's order (by number). */
export function byScope(scope: Scope): Question[] {
  return QUESTIONS.filter((q) => q.scope === scope).sort((a, b) => number(a) - number(b))
}

const number = (q: { code: string }) => Number(q.code.slice(1))

/** `ghgFeatureForQuestion`: DEFRA by number, not by scope, so Q17 and Q19 gate on Scope 3
 * DEFRA; every category on Scope 3 GHG Protocol. */
export function featureFor(code: string): string {
  if (isProtocol(code)) return 'ghg.scope3.protocol'
  const n = Number(code.slice(1))
  if (n <= 3) return 'ghg.scope1'
  if (n <= 5) return 'ghg.scope2'
  return 'ghg.scope3.defra'
}

export const scopeOf = (code: string): ScopeKey =>
  isProtocol(code) ? '3-ghg' : question(code).scope

/** A page: a DEFRA question, or a category with its methodology. */
export interface Step {
  code: string
  methodology?: string
}

/** The scope tabs: where each leads and the feature that shows it (SideNav.tsx). Scope 3
 * DEFRA opens on Q16 and the GHG Protocol on C1's average-data method, as today; the GHG
 * Protocol shows from 2020 on. */
export const SCOPE_TABS: readonly {
  scope: ScopeKey
  feature: string
  landing: Step
  fromYear?: number
}[] = [
  { scope: '1', feature: 'ghg.scope1', landing: { code: 'Q1' } },
  { scope: '2', feature: 'ghg.scope2', landing: { code: 'Q4' } },
  { scope: '3', feature: 'ghg.scope3.defra', landing: { code: 'Q16' } },
  {
    scope: '3-ghg',
    feature: 'ghg.scope3.protocol',
    landing: { code: 'C1', methodology: 'average_data_method' },
    fromYear: 2020,
  },
]

/** The DEFRA step after this one in its scope, wrapping to the first. */
function nextQuestionWrapping(code: string): Question {
  const steps = byScope(question(code).scope)
  const index = steps.findIndex((q) => q.code === code)
  return steps[(index + 1) % steps.length]
}

/** Skip & Next: the next question or category, wrapping to the first; a category opens on its
 * first methodology (AssessmentFormDetailV2.tsx:356-376). */
export function nextWrapping(code: string): Step {
  if (!isProtocol(code)) return { code: nextQuestionWrapping(code).code }
  const index = CATEGORIES.findIndex((c) => c.code === code)
  const next = CATEGORIES[(index + 1) % CATEGORIES.length]
  return { code: next.code, methodology: next.methodologies[0] }
}

/** Every methodology of every category, in the order Previous and Next walk them. */
export const PROTOCOL_STEPS: readonly Required<Step>[] = CATEGORIES.flatMap((c) =>
  c.methodologies.map((methodology) => ({ code: c.code, methodology })),
)

/** The neighbours for Previous and Next; none past either end, and none at all for a
 * methodology the walk doesn't hold (AssessmentFooterV2.tsx:84-127). */
export function neighbours(step: Step): { previous?: Step; next?: Step } {
  const steps: readonly Step[] = isProtocol(step.code)
    ? PROTOCOL_STEPS
    : byScope(question(step.code).scope).map((q) => ({ code: q.code }))
  const index = steps.findIndex(
    (s) => s.code === step.code && (s.methodology ?? null) === (step.methodology ?? null),
  )
  if (index === -1) return {}
  return { previous: steps[index - 1], next: steps[index + 1] }
}

export const QUESTION_ROUTE = '/ghg-emission/$siteId/$scopeSlug/$categorySlug'
export const METHODOLOGY_ROUTE = '/ghg-emission/$siteId/scope-3/$categorySlug/$methodologySlug'

export type EntryTarget =
  | {
      to: typeof QUESTION_ROUTE
      params: { siteId: string; scopeSlug: string; categorySlug: string }
    }
  | {
      to: typeof METHODOLOGY_ROUTE
      params: { siteId: string; categorySlug: string; methodologySlug: string }
    }

/** Where a step's page lives (`buildGhgAssessmentUrl`); a category without a methodology opens
 * on its first one. */
export function entryTarget(siteId: string, step: Step): EntryTarget {
  if (isProtocol(step.code)) {
    const c = category(step.code)
    return {
      to: METHODOLOGY_ROUTE,
      params: {
        siteId,
        categorySlug: c.slug,
        methodologySlug: methodologySlug(step.methodology ?? c.methodologies[0]),
      },
    }
  }
  const q = question(step.code)
  return {
    to: QUESTION_ROUTE,
    params: { siteId, scopeSlug: scopeSlug(q.scope), categorySlug: q.slug },
  }
}

/** Today's calculate action: the first enabled scope's first page
 * (feature-access/routes.ts:6-38), as params of the question route. A category goes there
 * under the `scope-3-ghg` slug, where no DEFRA slug shadows it, with its methodology in the
 * query; the route sends it on to the methodology page. */
export function siteEntry(features: FeatureStates, siteId: string, month: string, year: string) {
  const tab = SCOPE_TABS.find((s) => effectiveState(features, s.feature) === 'enabled')
  if (!tab) return null
  const { code, methodology } = tab.landing
  if (isProtocol(code)) {
    return {
      params: { siteId, scopeSlug: 'scope-3-ghg', categorySlug: category(code).slug },
      search: { month, year, methodology },
    }
  }
  const q = question(code)
  return {
    params: { siteId, scopeSlug: scopeSlug(q.scope), categorySlug: q.slug },
    search: { month, year },
  }
}

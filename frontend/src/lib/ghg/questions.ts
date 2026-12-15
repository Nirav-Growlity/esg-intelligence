import { effectiveState, type FeatureStates } from '@/lib/access'

/** The DEFRA questions Q1 to Q19 as `backend/ghg/questions.py` holds them: scope, slug,
 * feature and order. Names and titles are messages (`ghg.questions.<code>`). */

export type Scope = '1' | '2' | '3'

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

const BY_CODE = new Map(QUESTIONS.map((q) => [q.code, q]))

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

export const scopeSlug = (scope: Scope) => `scope-${scope}`

/** `ghgSlugToQuesCode` for the DEFRA questions. */
export function fromSlugs(scopeSlugValue: string, categorySlug: string): Question {
  const match = QUESTIONS.find(
    (q) => scopeSlug(q.scope) === scopeSlugValue && q.slug === categorySlug,
  )
  if (match) return match
  if (scopeSlugValue === 'scope-3' && categorySlug in LEGACY_SLUGS) {
    return question(LEGACY_SLUGS[categorySlug])
  }
  return question(FALLBACK_BY_SCOPE[scopeSlugValue] ?? 'Q1')
}

/** The questions of a scope in today's order (by number). */
export function byScope(scope: Scope): Question[] {
  return QUESTIONS.filter((q) => q.scope === scope).sort((a, b) => number(a) - number(b))
}

const number = (q: Question) => Number(q.code.slice(1))

/** `ghgFeatureForQuestion`: by number, not by scope, so Q17 and Q19 gate on Scope 3 DEFRA. */
export function featureFor(code: string): string {
  const n = Number(code.slice(1))
  if (n <= 3) return 'ghg.scope1'
  if (n <= 5) return 'ghg.scope2'
  return 'ghg.scope3.defra'
}

/** The scope tabs: where each leads and the feature that shows it (SideNav.tsx). Scope 3
 * DEFRA opens on Q16, as today. */
export const SCOPE_TABS: readonly { scope: Scope; feature: string; landing: string }[] = [
  { scope: '1', feature: 'ghg.scope1', landing: 'Q1' },
  { scope: '2', feature: 'ghg.scope2', landing: 'Q4' },
  { scope: '3', feature: 'ghg.scope3.defra', landing: 'Q16' },
]

/** The step after this one in its scope, wrapping to the first (Skip & Next). */
export function nextWrapping(code: string): Question {
  const steps = byScope(question(code).scope)
  const index = steps.findIndex((q) => q.code === code)
  return steps[(index + 1) % steps.length]
}

/** The neighbours for Previous and Next; none past either end. */
export function neighbours(code: string): { previous?: Question; next?: Question } {
  const steps = byScope(question(code).scope)
  const index = steps.findIndex((q) => q.code === code)
  return { previous: steps[index - 1], next: steps[index + 1] }
}

/** The path params of a question's entry page. */
export function entryParams(siteId: string, code: string) {
  const q = question(code)
  return { siteId, scopeSlug: scopeSlug(q.scope), categorySlug: q.slug }
}

/** Today's calculate action: the first enabled scope's first page. GHG Protocol pages
 * arrive with M5. */
export function siteEntry(features: FeatureStates, siteId: string, month: string, year: string) {
  const tab = SCOPE_TABS.find((s) => effectiveState(features, s.feature) === 'enabled')
  if (!tab) return null
  return { params: entryParams(siteId, tab.landing), search: { month, year } }
}

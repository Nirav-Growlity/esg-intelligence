import { Check, ChevronRight, Lock } from 'lucide-react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { EntryLink } from '@/components/ghg/entry-link'
import { Skeleton } from '@/components/ui/skeleton'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { effectiveState } from '@/lib/access'
import { useProtocolMetadata, useScopeQuestions } from '@/lib/ghg/api'
import {
  byScope,
  CATEGORIES,
  featureFor,
  SCOPE_TABS,
  type ScopeKey,
  type Step,
} from '@/lib/ghg/questions'
import { useStepNames } from '@/lib/ghg/use-step-names'
import { useGoToEntry } from '@/lib/ghg/use-go-to-entry'
import { useFeatures } from '@/lib/session'
import { cn } from '@/lib/utils'

interface Place {
  siteId: string
  scope: ScopeKey
  month: number
  year: number
}

/** Scope 1, 2, 3 DEFRA and 3 GHG Protocol (from 2020): a hidden feature drops its tab, a
 * locked one says so. */
export function ScopeTabs({ siteId, scope, month, year }: Place) {
  const t = useTranslations('ghg')
  const features = useFeatures()
  const goTo = useGoToEntry()
  const tabs = SCOPE_TABS.filter(
    (tab) =>
      effectiveState(features, tab.feature) !== 'hidden' &&
      (tab.fromYear === undefined || year >= tab.fromYear),
  )
  const both = tabs.some((tab) => tab.scope === '3') && tabs.some((tab) => tab.scope === '3-ghg')
  return (
    <Tabs
      value={scope}
      onValueChange={(next) => {
        const tab = tabs.find((x) => x.scope === next)
        if (!tab) return
        if (effectiveState(features, tab.feature) === 'locked') {
          toast.info(t('scopeNav.locked'))
          return
        }
        void goTo(siteId, tab.landing, { month: String(month), year: String(year) })
      }}
      className="max-w-full min-w-0"
    >
      {/* Four tabs are wider than a phone: the list scrolls, from its first tab. */}
      <TabsList
        aria-label={t('scopeNav.label')}
        className="max-w-full justify-start overflow-x-auto"
      >
        {tabs.map((tab) => (
          <TabsTrigger key={tab.scope} value={tab.scope} title={t(`scopeNav.${tab.scope}`)}>
            {effectiveState(features, tab.feature) === 'locked' && (
              <Lock data-icon="inline-start" />
            )}
            {tab.scope === '3' && both ? t('scopeNav.3') : t(`scopes.${tab.scope}`)}
          </TabsTrigger>
        ))}
      </TabsList>
    </Tabs>
  )
}

/** The scope's questions or categories in order, numbered "<scope>.<n>", the open one
 * highlighted and the filled ones marked; the open category lists its form's methodologies
 * (MenuNav.tsx). */
export function QuestionMenu({ siteId, step, scope, month, year }: Place & { step: Step }) {
  const t = useTranslations('ghg')
  const features = useFeatures()
  const protocol = scope === '3-ghg'
  const names = useStepNames(year, protocol)
  const metadata = useProtocolMetadata(year, protocol)
  const scopeQuestions = useScopeQuestions({ siteId, scope, month, year })
  const filled = new Set(
    scopeQuestions.data?.questions.filter((q) => q.filled).map((q) => q.code) ?? [],
  )
  const codes =
    scope === '3-ghg' ? CATEGORIES.map((c) => c.code) : byScope(scope).map((q) => q.code)
  const items = codes.filter((code) => effectiveState(features, featureFor(code)) !== 'hidden')
  const search = { month: String(month), year: String(year) }
  const number = protocol ? '3' : scope
  const optionsOf = (code: string) =>
    (protocol && metadata.data?.find((c) => c.code === code)?.methodologies) || []
  return (
    <nav aria-label={t(`scopeNav.${scope}`)} className="grid content-start gap-2">
      <h2 className="px-2 text-sm font-semibold">{t(`scopeNav.${scope}`)}</h2>
      {!items.length ? (
        <p className="px-2 text-sm text-muted-foreground">{t('scopeNav.noQuestions')}</p>
      ) : (
        <ol className="grid gap-0.5">
          {items.map((code, index) => {
            const current = code === step.code
            const locked = effectiveState(features, featureFor(code)) === 'locked'
            const done = filled.has(code)
            const options = optionsOf(code)
            const target: Step = current ? step : { code, methodology: options.at(0)?.value }
            const content = (
              <>
                <span className="w-8 shrink-0 text-xs text-muted-foreground tabular-nums">
                  {number}.{index + 1}
                </span>
                <span className="min-w-0 flex-1 truncate">{t(`questions.${code}.name`)}</span>
                {locked ? (
                  <Lock className="size-3.5 text-muted-foreground" aria-hidden />
                ) : done ? (
                  <Check className="size-3.5 text-success" aria-hidden />
                ) : (
                  current && <ChevronRight className="size-3.5" aria-hidden />
                )}
              </>
            )
            const row = cn(
              'flex w-full items-center gap-1 rounded-md px-2 py-1.5 text-left text-sm transition-colors hover:bg-muted',
              current
                ? 'bg-accent font-medium text-accent-foreground hover:bg-accent'
                : done
                  ? 'text-success'
                  : 'text-muted-foreground',
            )
            return (
              <li key={code}>
                {locked ? (
                  <button
                    type="button"
                    className={row}
                    onClick={() => toast.info(t('scopeNav.locked'))}
                  >
                    {content}
                  </button>
                ) : (
                  <EntryLink
                    siteId={siteId}
                    step={target}
                    search={search}
                    aria-current={current ? 'page' : undefined}
                    className={row}
                  >
                    {content}
                  </EntryLink>
                )}
                {current && !locked && options.length > 0 && (
                  <ul
                    aria-label={t('scopeNav.methodologiesLabel')}
                    className="mt-0.5 mb-1 ml-5 grid gap-0.5 border-l pl-2"
                  >
                    {options.map((option) => {
                      const active = option.value === step.methodology
                      return (
                        <li key={option.value}>
                          <EntryLink
                            siteId={siteId}
                            step={{ code, methodology: option.value }}
                            search={search}
                            aria-current={active ? 'page' : undefined}
                            className={cn(
                              'block truncate rounded-md px-2 py-1 text-xs transition-colors hover:bg-muted',
                              active
                                ? 'font-medium text-primary'
                                : 'text-muted-foreground hover:text-foreground',
                            )}
                          >
                            {names.methodologyName(code, option.value)}
                          </EntryLink>
                        </li>
                      )
                    })}
                  </ul>
                )}
              </li>
            )
          })}
        </ol>
      )}
      {scopeQuestions.isPending && <Skeleton className="mx-2 h-1 w-24" />}
    </nav>
  )
}

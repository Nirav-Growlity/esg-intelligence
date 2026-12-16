import { Link, useNavigate } from '@tanstack/react-router'
import { Check, ChevronRight, Lock } from 'lucide-react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { Skeleton } from '@/components/ui/skeleton'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { effectiveState } from '@/lib/access'
import { useScopeQuestions } from '@/lib/ghg/api'
import { byScope, entryParams, featureFor, SCOPE_TABS, type Scope } from '@/lib/ghg/questions'
import { useFeatures } from '@/lib/session'
import { cn } from '@/lib/utils'

interface Place {
  siteId: string
  code: string
  scope: Scope
  month: number
  year: number
}

/** Scope 1, 2 and 3 (DEFRA): a hidden feature drops its tab, a locked one says so. */
export function ScopeTabs({ siteId, scope, month, year }: Omit<Place, 'code'>) {
  const t = useTranslations('ghg')
  const features = useFeatures()
  const navigate = useNavigate()
  const tabs = SCOPE_TABS.filter((tab) => effectiveState(features, tab.feature) !== 'hidden')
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
        void navigate({
          to: '/ghg-emission/$siteId/$scopeSlug/$categorySlug',
          params: entryParams(siteId, tab.landing),
          search: { month: String(month), year: String(year) },
        })
      }}
    >
      <TabsList aria-label={t('scopeNav.label')}>
        {tabs.map((tab) => (
          <TabsTrigger key={tab.scope} value={tab.scope} title={t(`scopeNav.${tab.scope}`)}>
            {effectiveState(features, tab.feature) === 'locked' && (
              <Lock data-icon="inline-start" />
            )}
            {t(`scopes.${tab.scope}`)}
          </TabsTrigger>
        ))}
      </TabsList>
    </Tabs>
  )
}

/** The questions of the scope in order, numbered "<scope>.<n>", the open one highlighted and
 * the filled ones marked (MenuNav.tsx). */
export function QuestionMenu({ siteId, code, scope, month, year }: Place) {
  const t = useTranslations('ghg')
  const features = useFeatures()
  const scopeQuestions = useScopeQuestions({ siteId, scope, month, year })
  const filled = new Set(
    scopeQuestions.data?.questions.filter((q) => q.filled).map((q) => q.code) ?? [],
  )
  const items = byScope(scope).filter(
    (q) => effectiveState(features, featureFor(q.code)) !== 'hidden',
  )
  return (
    <nav aria-label={t(`scopeNav.${scope}`)} className="grid content-start gap-2">
      <h2 className="px-2 text-sm font-semibold">{t(`scopeNav.${scope}`)}</h2>
      {!items.length ? (
        <p className="px-2 text-sm text-muted-foreground">{t('scopeNav.noQuestions')}</p>
      ) : (
        <ol className="grid gap-0.5">
          {items.map((q, index) => {
            const current = q.code === code
            const locked = effectiveState(features, featureFor(q.code)) === 'locked'
            const done = filled.has(q.code)
            const content = (
              <>
                <span className="w-8 shrink-0 text-xs text-muted-foreground tabular-nums">
                  {scope}.{index + 1}
                </span>
                <span className="min-w-0 flex-1 truncate">{t(`questions.${q.code}.name`)}</span>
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
              <li key={q.code}>
                {locked ? (
                  <button
                    type="button"
                    className={row}
                    onClick={() => toast.info(t('scopeNav.locked'))}
                  >
                    {content}
                  </button>
                ) : (
                  <Link
                    to="/ghg-emission/$siteId/$scopeSlug/$categorySlug"
                    params={entryParams(siteId, q.code)}
                    search={{ month: String(month), year: String(year) }}
                    aria-current={current ? 'page' : undefined}
                    className={row}
                  >
                    {content}
                  </Link>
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

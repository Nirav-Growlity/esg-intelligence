import { Check, EyeOff, Lock } from 'lucide-react'
import { useState } from 'react'
import { useTranslations } from 'use-intl'

import type { CatalogNode } from '@/api/generated/model'
import type { OrgDraft } from '@/components/admin/use-org-draft'
import { SimpleSelect } from '@/components/simple-select'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { effectiveState, type FeatureState } from '@/lib/access'
import { enabledIn, type FeatureLine, linesOf, matchingFeatures } from '@/lib/admin/features'
import { cn } from '@/lib/utils'

const STATES = ['enabled', 'locked', 'hidden'] as const
const ICONS = { enabled: Check, locked: Lock, hidden: EyeOff }

/** A feature's state in words, with its icon. */
export function FeatureStateText({ state }: { state: FeatureState }) {
  const t = useTranslations('admin.features')
  const Icon = ICONS[state]
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 whitespace-nowrap',
        state !== 'enabled' && 'text-muted-foreground',
      )}
    >
      <Icon aria-hidden className="size-3.5 shrink-0" />
      {t(state)}
    </span>
  )
}

/** What an organization may use: the areas on the left, one area's features on the right. Read
 * as text, and set by hand only on a Custom plan. */
export function FeatureAccess({
  features,
  editable,
  query,
  onPick,
}: {
  features: OrgDraft['features']
  editable: boolean
  query: string
  onPick: (key: string, state: string) => void
}) {
  const t = useTranslations('admin.customer.features')
  const tc = useTranslations('app.common')
  const tr = useTranslations('admin.customer')
  const { catalog, states, changes, loading, failed } = features
  const [picked, setPicked] = useState<string | null>(null)

  if (failed && !catalog) {
    return (
      <div className="flex flex-wrap items-center gap-3 rounded-xl border bg-card p-4">
        <p role="alert" className="text-sm text-destructive">
          {tc('loadFailed')}
        </p>
        <Button variant="outline" size="sm" onClick={features.retry}>
          {tr('tryAgain')}
        </Button>
      </div>
    )
  }
  if (!catalog) return <Skeleton className="h-96 w-full rounded-xl" />

  const area = catalog.find(({ key }) => key === picked) ?? catalog.at(0)
  const searching = query.trim() !== ''
  const lines = searching ? matchingFeatures(catalog, query) : area ? linesOf([area]) : []
  const before = new Map(changes.map((change) => [change.key, change.before as FeatureState]))
  const changedIn = (node: CatalogNode) =>
    changes.filter(({ key }) => key === node.key || key.startsWith(`${node.key}.`)).length
  const summary = (node: CatalogNode) => {
    const { on, total } = enabledIn(node, states)
    return total ? t('nOf', { on, total }) : null
  }

  return (
    <div
      aria-busy={loading}
      className={cn(
        'grid overflow-hidden rounded-xl border bg-card transition-opacity md:grid-cols-[17rem_minmax(0,1fr)]',
        loading && 'opacity-60',
      )}
    >
      <nav
        aria-label={t('areas')}
        className="hidden content-start gap-px border-r bg-muted/40 p-2 md:grid"
      >
        {catalog.map((node) => {
          const current = !searching && node.key === area?.key
          const count = changedIn(node)
          const state = effectiveState(states, node.key)
          return (
            <button
              key={node.key}
              type="button"
              aria-current={current ? 'true' : undefined}
              disabled={searching}
              onClick={() => setPicked(node.key)}
              className="flex min-h-8 items-center gap-2 rounded-md px-2 py-1 text-left text-sm text-muted-foreground transition-colors outline-none hover:bg-muted hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50 disabled:hover:bg-transparent disabled:hover:text-muted-foreground aria-[current=true]:bg-accent aria-[current=true]:font-medium aria-[current=true]:text-accent-foreground"
            >
              <span className="min-w-0 flex-1">{node.label}</span>
              {count > 0 && (
                <Badge className="h-4 bg-accent px-1.5 text-accent-foreground">{count}</Badge>
              )}
              <span className="text-xs tabular-nums">
                {state === 'enabled' ? summary(node) : <StateWord state={state} />}
              </span>
            </button>
          )
        })}
      </nav>
      <div className="min-w-0">
        {!searching && area && (
          <div className="border-b p-3 md:hidden">
            <SimpleSelect
              aria-label={t('area')}
              value={area.key}
              onChange={setPicked}
              options={catalog.map(({ key, label }) => ({ value: key, label }))}
            />
          </div>
        )}
        {lines.length ? (
          <ul className="divide-y">
            {lines.map((line) => (
              <FeatureRow
                key={line.node.key}
                line={line}
                own={(states[line.node.key] ?? 'hidden') as FeatureState}
                effective={effectiveState(states, line.node.key)}
                was={before.get(line.node.key)}
                summary={line.node.children.length ? summary(line.node) : null}
                editable={editable && !loading}
                onPick={onPick}
              />
            ))}
          </ul>
        ) : (
          <p className="px-4 py-10 text-center text-sm text-muted-foreground">{t('none')}</p>
        )}
      </div>
    </div>
  )
}

function StateWord({ state }: { state: FeatureState }) {
  return useTranslations('admin.features')(state)
}

function FeatureRow({
  line: { node, depth },
  own,
  effective,
  was,
  summary,
  editable,
  onPick,
}: {
  line: FeatureLine
  own: FeatureState
  effective: FeatureState
  was: FeatureState | undefined
  summary: string | null
  editable: boolean
  onPick: (key: string, state: string) => void
}) {
  const t = useTranslations('admin.customer.features')
  const ts = useTranslations('admin.features')
  return (
    <li
      className="flex min-h-10 flex-wrap items-center justify-between gap-x-4 gap-y-1 py-1.5 pr-3 text-sm"
      style={{ paddingLeft: `${0.75 + depth * 1.25}rem` }}
    >
      <span className="flex min-w-0 flex-wrap items-center gap-x-2.5 gap-y-1">
        <span
          className={cn(
            depth === 0 && 'font-medium',
            // Its own setting stands, but a parent that is off closes it.
            effective !== own && 'text-muted-foreground',
          )}
        >
          {node.label}
        </span>
        {summary && <span className="text-xs text-muted-foreground tabular-nums">{summary}</span>}
        {was && (
          <Badge className="h-4 bg-accent px-1.5 text-accent-foreground">
            {t('was', { state: ts(was) })}
          </Badge>
        )}
      </span>
      {editable ? (
        <ToggleGroup
          aria-label={ts('stateOf', { feature: node.label })}
          value={[own]}
          // One state is always chosen; pressing the current one again keeps it.
          onValueChange={(next) => {
            if (next[0]) onPick(node.key, next[0])
          }}
          size="sm"
          spacing={0}
          className="ml-auto shrink-0"
        >
          {STATES.map((state) => (
            <ToggleGroupItem key={state} value={state} className="px-2.5">
              {ts(state)}
            </ToggleGroupItem>
          ))}
        </ToggleGroup>
      ) : (
        <FeatureStateText state={effective} />
      )}
    </li>
  )
}

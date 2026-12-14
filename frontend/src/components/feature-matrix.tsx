import { ChevronRight } from 'lucide-react'
import { useTranslations } from 'use-intl'

import type { CatalogNode } from '@/api/generated/model'
import { cn } from '@/lib/utils'

const STATES = ['enabled', 'locked', 'hidden'] as const

/** The staff matrix editor: one state per catalog key (permissions.md, feature flags). */
export function FeatureMatrix({
  catalog,
  states,
  editable,
  onChange,
}: {
  catalog: CatalogNode[]
  states: Record<string, string>
  editable: boolean
  onChange: (key: string, state: string) => void
}) {
  return (
    <div className="divide-y rounded-[14px] border">
      {catalog.map((node) => (
        <details key={node.key} className="group">
          <summary className="flex cursor-pointer list-none items-center gap-2 px-3 py-2 outline-none focus-visible:ring-3 focus-visible:ring-ring/50 [&::-webkit-details-marker]:hidden">
            <ChevronRight
              className={cn(
                'size-4 shrink-0 text-muted-foreground transition-transform group-open:rotate-90',
                !node.children.length && 'invisible',
              )}
              aria-hidden
            />
            <span className="flex-1 text-sm font-medium">{node.label}</span>
            <StatePicker
              featureKey={node.key}
              label={node.label}
              value={states[node.key] ?? 'hidden'}
              editable={editable}
              onChange={onChange}
            />
          </summary>
          {node.children.length > 0 && (
            <div className="pb-2">
              <Children nodes={node.children} depth={1} {...{ states, editable, onChange }} />
            </div>
          )}
        </details>
      ))}
    </div>
  )
}

function Children({
  nodes,
  depth,
  states,
  editable,
  onChange,
}: {
  nodes: CatalogNode[]
  depth: number
  states: Record<string, string>
  editable: boolean
  onChange: (key: string, state: string) => void
}) {
  return nodes.map((node) => (
    <div key={node.key}>
      <div
        className="flex items-center gap-2 py-1 pr-3 text-sm"
        style={{ paddingLeft: `${0.75 + depth * 1.25}rem` }}
      >
        <span className="flex-1 text-muted-foreground">{node.label}</span>
        <StatePicker
          featureKey={node.key}
          label={node.label}
          value={states[node.key] ?? 'hidden'}
          editable={editable}
          onChange={onChange}
        />
      </div>
      {node.children.length > 0 && (
        <Children nodes={node.children} depth={depth + 1} {...{ states, editable, onChange }} />
      )}
    </div>
  ))
}

function StatePicker({
  featureKey,
  label,
  value,
  editable,
  onChange,
}: {
  featureKey: string
  label: string
  value: string
  editable: boolean
  onChange: (key: string, state: string) => void
}) {
  const t = useTranslations('admin.features')
  return (
    <div
      role="radiogroup"
      aria-label={t('stateOf', { feature: label })}
      className="flex shrink-0 rounded-full bg-muted p-0.5"
      onClick={(e) => e.stopPropagation()}
    >
      {STATES.map((state) => (
        <label
          key={state}
          className={cn(
            'rounded-full px-2.5 py-0.5 text-xs font-medium text-muted-foreground has-focus-visible:ring-2 has-focus-visible:ring-ring/50',
            editable && 'cursor-pointer hover:text-foreground',
            value === state && 'bg-background text-foreground shadow-sm',
            value === state && state === 'enabled' && 'text-success',
          )}
        >
          <input
            type="radio"
            className="sr-only"
            name={`feature-${featureKey}`}
            value={state}
            checked={value === state}
            disabled={!editable}
            onChange={() => onChange(featureKey, state)}
          />
          {t(state)}
        </label>
      ))}
    </div>
  )
}

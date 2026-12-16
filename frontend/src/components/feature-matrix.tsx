import { ChevronRight } from 'lucide-react'
import { useTranslations } from 'use-intl'

import type { CatalogNode } from '@/api/generated/model'
import { Button } from '@/components/ui/button'
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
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
        <Collapsible key={node.key} className="group/feature">
          {/* The picker sits beside the trigger, not inside it: no controls nested in a button. */}
          <div className="flex items-center gap-2 py-1 pr-3 pl-1">
            <CollapsibleTrigger
              disabled={!node.children.length}
              render={<Button variant="ghost" size="sm" />}
              className="flex-1 justify-start gap-2 font-medium text-foreground disabled:opacity-100"
            >
              <ChevronRight
                className={cn(
                  'text-muted-foreground transition-transform group-data-open/feature:rotate-90',
                  !node.children.length && 'invisible',
                )}
                aria-hidden
              />
              {node.label}
            </CollapsibleTrigger>
            <StatePicker
              featureKey={node.key}
              label={node.label}
              value={states[node.key] ?? 'hidden'}
              editable={editable}
              onChange={onChange}
            />
          </div>
          {node.children.length > 0 && (
            <CollapsibleContent className="pb-2">
              <Children nodes={node.children} depth={1} {...{ states, editable, onChange }} />
            </CollapsibleContent>
          )}
        </Collapsible>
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
    <ToggleGroup
      aria-label={t('stateOf', { feature: label })}
      value={[value]}
      // One state is always chosen; pressing the current one again keeps it.
      onValueChange={(next) => {
        if (next[0]) onChange(featureKey, next[0])
      }}
      disabled={!editable}
      size="sm"
      spacing={0}
      className="shrink-0 rounded-full bg-muted p-0.5"
    >
      {STATES.map((state) => (
        <ToggleGroupItem
          key={state}
          value={state}
          className={cn(
            'h-6 rounded-full! px-2.5 text-xs text-muted-foreground disabled:opacity-100 aria-pressed:bg-background aria-pressed:text-foreground aria-pressed:shadow-sm',
            state === 'enabled' && 'aria-pressed:text-success',
          )}
        >
          {t(state)}
        </ToggleGroupItem>
      ))}
    </ToggleGroup>
  )
}

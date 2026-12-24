import { useTranslations } from 'use-intl'

import type { FilterOptions } from '@/api/generated/model'
import type { Option } from '@/components/simple-select'
import {
  type AuditSearch,
  auditToday,
  matchingPreset,
  PRESETS,
  type Preset,
  presetRange,
} from '@/lib/audit'

import type { Variant } from './api'
import { useAuditLabels } from './labels'

export const PLATFORM = '__platform'
export const SOURCES = ['web', 'bulk_import', 'system', 'script', 'legacy']

/** Old and new action strings with the same label are one option. */
export function useActionOptions(options: FilterOptions | undefined): Option[] {
  const labels = useAuditLabels()
  const groups = new Map<string, string[]>()
  for (const { value } of options?.actions ?? []) {
    const label = labels.action(value)
    groups.set(label, [...(groups.get(label) ?? []), value])
  }
  return [...groups].map(([label, values]) => ({ value: values.join(','), label }))
}

export const chosenAction = (actions: Option[], search: AuditSearch) =>
  actions.find(({ value }) => value.split(',').some((v) => search.action?.includes(v)))?.value

/** One thing a staff log can be narrowed by: picked from a list, or typed. */
export interface FilterKind {
  key: 'time' | 'period' | 'changedField' | 'record' | 'list'
  id: string
  label: string
  options: Option[]
  value: string | undefined
  pick: (value: string) => AuditSearch
}

/** What a staff log can be narrowed by right now, in the order of the menu. */
export function useFilterKinds({
  variant,
  orgId,
  search,
  options,
}: {
  variant: Variant
  /** The one organization this log is about; it can't be changed. */
  orgId?: string
  search: AuditSearch
  options: FilterOptions | undefined
}): FilterKind[] {
  const t = useTranslations('audit')
  const labels = useAuditLabels()
  const actions = useActionOptions(options)
  const today = auditToday()
  const recordTypes = Object.keys(t.raw('recordTypes') as Record<string, string>)
  const list = (
    id: string,
    label: string,
    choices: Option[],
    value: string | undefined,
    pick: FilterKind['pick'],
  ): FilterKind => ({ key: 'list', id, label, options: choices, value, pick })

  const kinds: (FilterKind | false)[] = [
    {
      key: 'time',
      id: 'time',
      label: t('drawer.time'),
      options: PRESETS.map((preset) => ({
        value: preset,
        label: t(`filters.timeRanges.${preset}`),
      })),
      value: matchingPreset(search, today) ?? undefined,
      pick: (preset) => presetRange(preset as Preset, today),
    },
    !orgId &&
      list(
        'organization',
        t('filters.organization'),
        [
          { value: PLATFORM, label: t('platform') },
          ...(options?.organizations ?? []).map((o) => ({ value: o.id, label: o.name ?? o.id })),
        ],
        search.platformOnly ? PLATFORM : search.orgId,
        (value) => ({
          orgId: value === PLATFORM ? undefined : value,
          platformOnly: value === PLATFORM || undefined,
          actorId: undefined,
        }),
      ),
    // Across every organization the people would run into thousands.
    (variant !== 'growlity' || !!orgId || !!search.orgId) &&
      list(
        'person',
        t('filters.person'),
        [
          { value: 'me', label: t('me') },
          ...(options?.actors ?? []).map((a) => ({ value: a.id, label: a.name })),
        ],
        search.actorId?.[0],
        (value) => ({ actorId: [value] }),
      ),
    list(
      'module',
      t('filters.module'),
      (options?.modules ?? []).map((m) => ({ value: m.value, label: labels.module(m.value) })),
      search.module?.[0],
      (value) => ({ module: [value] }),
    ),
    list('action', t('filters.action'), actions, chosenAction(actions, search), (value) => ({
      action: value.split(','),
    })),
    !!options?.sites.length &&
      list(
        'site',
        t('filters.site'),
        options.sites.map((s) => ({ value: s.id, label: s.name ?? s.id })),
        search.siteId?.[0],
        (value) => ({ siteId: [value] }),
      ),
    !!options?.questions.length &&
      list(
        'question',
        t('question'),
        options.questions.map((q) => ({
          value: q.code,
          label: `${labels.module(q.module)}: ${q.label}`,
        })),
        search.quesCode?.[0],
        (value) => ({ quesCode: [value] }),
      ),
    list(
      'source',
      t('source'),
      SOURCES.map((s) => ({ value: s, label: labels.source(s) })),
      search.source?.[0],
      (value) => ({ source: [value] }),
    ),
    {
      key: 'record',
      id: 'record',
      label: t('record'),
      options: recordTypes.map((r) => ({ value: r, label: labels.objectType(r) })),
      value: search.objectType,
      pick: (value) => ({ objectType: value || undefined }),
    },
    {
      key: 'changedField',
      id: 'changedField',
      label: t('changedField'),
      options: [],
      value: search.changedField,
      pick: (value) => ({ changedField: value || undefined }),
    },
    {
      key: 'period',
      id: 'period',
      label: t('reportingPeriod'),
      options: [],
      value: search.periodFrom ?? search.periodTo,
      pick: () => ({}),
    },
  ]
  return kinds.filter((kind) => kind !== false)
}

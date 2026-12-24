import { useFormatter, useTranslations } from 'use-intl'

import type { FilterOptions } from '@/api/generated/model'
import type { AuditSearch } from '@/lib/audit'

import { useAuditLabels } from './labels'

export interface Chip {
  key: string
  label: string
  /** What it narrows, and the value without it, where the two are shown apart. */
  kind?: string
  value?: string
  remove: AuditSearch
}

/** The active filters, each removable, in the order they are shown. */
export function useChips(search: AuditSearch, options: FilterOptions | undefined): Chip[] {
  const t = useTranslations('audit')
  const labels = useAuditLabels()
  const format = useFormatter()
  const chips: Chip[] = []
  const day = (value: string) =>
    format.dateTime(new Date(`${value}T00:00:00`), { dateStyle: 'medium' })
  const name = (list: { id: string; name: string | null }[] | undefined, id: string) =>
    list?.find((item) => item.id === id)?.name ?? id

  if (search.q) chips.push({ key: 'q', label: `"${search.q}"`, remove: { q: undefined } })
  if (search.from || search.to) {
    chips.push({
      key: 'range',
      kind: t('drawer.time'),
      label: [search.from && day(search.from), search.to && day(search.to)]
        .filter(Boolean)
        .join(' – '),
      remove: { from: undefined, to: undefined },
    })
  }
  if (search.platformOnly) {
    chips.push({
      key: 'platform',
      kind: t('filters.organization'),
      label: t('platform'),
      remove: { platformOnly: undefined },
    })
  }
  if (search.orgId) {
    chips.push({
      key: 'org',
      kind: t('filters.organization'),
      label: name(options?.organizations, search.orgId),
      remove: { orgId: undefined, actorId: undefined },
    })
  }
  for (const id of search.actorId ?? []) {
    chips.push({
      key: `actor-${id}`,
      kind: t('filters.person'),
      label: id === 'me' ? t('me') : name(options?.actors, id),
      remove: { actorId: search.actorId?.filter((a) => a !== id) },
    })
  }
  for (const m of search.module ?? []) {
    chips.push({
      key: `module-${m}`,
      kind: t('filters.module'),
      label: labels.module(m),
      remove: { module: search.module?.filter((x) => x !== m) },
    })
  }
  if (search.action?.length) {
    chips.push({
      key: 'action',
      kind: t('filters.action'),
      label: [...new Set(search.action.map(labels.action))].join(', '),
      remove: { action: undefined },
    })
  }
  for (const s of search.siteId ?? []) {
    chips.push({
      key: `site-${s}`,
      kind: t('filters.site'),
      label: name(options?.sites, s),
      remove: { siteId: search.siteId?.filter((x) => x !== s) },
    })
  }
  for (const q of search.quesCode ?? []) {
    chips.push({
      key: `q-${q}`,
      kind: t('question'),
      label: options?.questions.find((o) => o.code === q)?.label ?? q,
      remove: { quesCode: search.quesCode?.filter((x) => x !== q) },
    })
  }
  if (search.periodFrom || search.periodTo) {
    const months = [search.periodFrom?.slice(0, 7), search.periodTo?.slice(0, 7)]
      .filter(Boolean)
      .join(' – ')
    chips.push({
      key: 'period',
      kind: t('reportingPeriod'),
      label: `${t('reportingPeriod')}: ${months}`,
      value: months,
      remove: { periodFrom: undefined, periodTo: undefined },
    })
  }
  if (search.changedField) {
    chips.push({
      key: 'field',
      kind: t('changedField'),
      label: `${t('changed')}: ${labels.field(search.changedField)}`,
      value: labels.field(search.changedField),
      remove: { changedField: undefined },
    })
  }
  for (const s of search.source ?? []) {
    chips.push({
      key: `source-${s}`,
      kind: t('source'),
      label: labels.source(s),
      remove: { source: search.source?.filter((x) => x !== s) },
    })
  }
  if (search.objectType || search.objectId) {
    chips.push({
      key: 'record',
      kind: t('record'),
      label: [search.objectType && labels.objectType(search.objectType), search.objectId]
        .filter(Boolean)
        .join(' '),
      remove: { objectType: undefined, objectId: undefined },
    })
  }
  if (search.requestId) {
    chips.push({ key: 'request', label: t('requestId'), remove: { requestId: undefined } })
  }
  return chips
}

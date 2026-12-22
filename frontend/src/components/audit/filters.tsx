import { Search, SlidersHorizontal, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useTranslations } from 'use-intl'

import type { FilterOptions } from '@/api/generated/model'
import { type Option, SimpleSelect } from '@/components/simple-select'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import {
  activeQuickView,
  applyQuickView,
  type AuditSearch,
  auditToday,
  matchingPreset,
  PRESETS,
  presetRange,
  QUICK_VIEWS,
} from '@/lib/audit'
import { useDebounced } from '@/lib/use-debounced'

import type { Variant } from './api'
import type { Chip } from './chips'
import { ExportMenu } from './export-menu'
import { useAuditLabels } from './labels'

const PLATFORM = '__platform'
const SOURCES = ['web', 'bulk_import', 'system', 'script', 'legacy']
const VIEW_LABEL = {
  all: 'allActivity',
  mine: 'myActivity',
  deletes: 'deletes',
  approvals: 'approvals',
  bulk: 'bulkImports',
} as const

interface Props {
  variant: Variant
  search: AuditSearch
  options: FilterOptions | undefined
  onChange: (next: AuditSearch) => void
}

export function QuickViews({ search, onChange }: Pick<Props, 'search' | 'onChange'>) {
  const t = useTranslations('audit.tabs')
  const active = activeQuickView(search)
  return (
    <ToggleGroup
      aria-label={t('allActivity')}
      value={active ? [active] : []}
      // Pressing the active view again would clear the group; a view stays selected instead.
      onValueChange={(next) => {
        const view = QUICK_VIEWS.find((v) => v === next[0])
        if (view) onChange(applyQuickView(view, search))
      }}
      spacing={1}
      className="mb-4 max-w-full overflow-x-auto rounded-lg bg-muted p-[3px]"
    >
      {QUICK_VIEWS.map((view) => (
        <ToggleGroupItem
          key={view}
          value={view}
          className="px-3 aria-pressed:text-foreground *:data-[slot=toggle-group-pill]:bg-background *:data-[slot=toggle-group-pill]:shadow-sm"
        >
          {t(VIEW_LABEL[view])}
        </ToggleGroupItem>
      ))}
    </ToggleGroup>
  )
}

const one = (value: string) => (value ? [value] : undefined)

export function AuditFilters({ variant, search, options, onChange }: Props) {
  const t = useTranslations('audit')
  const labels = useAuditLabels()
  const set = (patch: AuditSearch) => onChange({ ...search, ...patch, page: undefined })
  const platform = variant !== 'org'

  const [text, setText] = useState(search.q ?? '')
  const settled = useDebounced(text)
  useEffect(() => {
    if (settled !== (search.q ?? '')) set({ q: settled || undefined })
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only the settled text drives this
  }, [settled])
  // Chips and quick views change the search from outside the box.
  const [shownQ, setShownQ] = useState(search.q)
  if (shownQ !== search.q) {
    setShownQ(search.q)
    setText(search.q ?? '')
  }

  const today = auditToday()
  const preset = matchingPreset(search, today)
  const presetOptions: Option[] = PRESETS.map((p) => ({
    value: p,
    label: t(`filters.timeRanges.${p}`),
  }))
  if (!preset) presetOptions.push({ value: 'custom', label: t('filters.timeRanges.customRange') })

  // Old and new action strings with the same label are one option.
  const actionGroups = new Map<string, string[]>()
  for (const { value } of options?.actions ?? []) {
    const label = labels.action(value)
    actionGroups.set(label, [...(actionGroups.get(label) ?? []), value])
  }
  const actionOptions = [...actionGroups].map(([label, values]) => ({
    value: values.join(','),
    label,
  }))
  const currentAction =
    actionOptions.find((o) => o.value.split(',').some((v) => search.action?.includes(v)))?.value ??
    ''

  const showPerson = variant !== 'growlity' || !!search.orgId
  const orgValue = search.platformOnly ? PLATFORM : (search.orgId ?? '')

  return (
    <div className="mb-3 flex flex-wrap items-center gap-2">
      <div className="relative w-full sm:w-64">
        <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
        <Input
          type="search"
          aria-label={t('searchAuditLog')}
          placeholder={t('searchPlaceholder')}
          value={text}
          onChange={(e) => setText(e.target.value)}
          className="pl-9"
        />
      </div>
      <SimpleSelect
        aria-label={t('drawer.time')}
        className="w-40 max-sm:w-[calc(50%-0.25rem)]"
        value={preset ?? 'custom'}
        onChange={(value) => value !== 'custom' && set(presetRange(value as never, today))}
        options={presetOptions}
      />
      {platform && (
        <SimpleSelect
          aria-label={t('filters.organization')}
          className="w-52 max-sm:w-[calc(50%-0.25rem)]"
          value={orgValue}
          onChange={(value) =>
            set({
              orgId: value && value !== PLATFORM ? value : undefined,
              platformOnly: value === PLATFORM || undefined,
              actorId: undefined,
            })
          }
          options={[
            { value: '', label: t('allOrganizations') },
            { value: PLATFORM, label: t('platform') },
            ...(options?.organizations ?? []).map((o) => ({ value: o.id, label: o.name ?? o.id })),
          ]}
        />
      )}
      {showPerson && (
        <SimpleSelect
          aria-label={t('filters.person')}
          className="w-44 max-sm:w-[calc(50%-0.25rem)]"
          value={search.actorId?.[0] ?? ''}
          onChange={(value) => set({ actorId: one(value) })}
          options={[
            { value: '', label: t('anyone') },
            { value: 'me', label: t('me') },
            ...(options?.actors ?? []).map((a) => ({ value: a.id, label: a.name })),
          ]}
        />
      )}
      <SimpleSelect
        aria-label={t('filters.module')}
        className="w-44 max-sm:w-[calc(50%-0.25rem)]"
        value={search.module?.[0] ?? ''}
        onChange={(value) => set({ module: one(value) })}
        options={[
          { value: '', label: t('anyModule') },
          ...(options?.modules ?? []).map((m) => ({
            value: m.value,
            label: labels.module(m.value),
          })),
        ]}
      />
      <SimpleSelect
        aria-label={t('filters.action')}
        className="w-44 max-sm:w-[calc(50%-0.25rem)]"
        value={currentAction}
        onChange={(value) => set({ action: value ? value.split(',') : undefined })}
        options={[{ value: '', label: t('anyAction') }, ...actionOptions]}
      />
      {!!options?.sites.length && (
        <SimpleSelect
          aria-label={t('filters.site')}
          className="w-44 max-sm:w-[calc(50%-0.25rem)]"
          value={search.siteId?.[0] ?? ''}
          onChange={(value) => set({ siteId: one(value) })}
          options={[
            { value: '', label: t('anySite') },
            ...options.sites.map((s) => ({ value: s.id, label: s.name ?? s.id })),
          ]}
        />
      )}
      <MoreFilters search={search} options={options} set={set} />
      {variant !== 'admin' && (
        <div className="ml-auto">
          <ExportMenu variant={variant} search={search} />
        </div>
      )}
    </div>
  )
}

function MoreFilters({
  search,
  options,
  set,
}: {
  search: AuditSearch
  options: FilterOptions | undefined
  set: (patch: AuditSearch) => void
}) {
  const t = useTranslations('audit')
  const labels = useAuditLabels()
  const recordTypes = Object.keys(t.raw('recordTypes') as Record<string, string>)
  const month = (value?: string) => value?.slice(0, 7) ?? ''
  return (
    <Popover>
      <PopoverTrigger render={<Button variant="outline" />}>
        <SlidersHorizontal data-icon="inline-start" />
        {t('filters.moreFilters')}
      </PopoverTrigger>
      <PopoverContent align="end" className="grid w-80 gap-3">
        <div className="grid grid-cols-2 gap-2">
          <Label className="col-span-2">{t('drawer.time')}</Label>
          <Input
            type="date"
            aria-label={t('from')}
            value={search.from ?? ''}
            onChange={(e) => set({ from: e.target.value || undefined })}
          />
          <Input
            type="date"
            aria-label={t('to')}
            value={search.to ?? ''}
            onChange={(e) => set({ to: e.target.value || undefined })}
          />
        </div>
        {!!options?.questions.length && (
          <div className="grid gap-1.5">
            <Label htmlFor="audit-question">{t('question')}</Label>
            <SimpleSelect
              id="audit-question"
              value={search.quesCode?.[0] ?? ''}
              onChange={(value) => set({ quesCode: one(value) })}
              options={[
                { value: '', label: t('anyQuestion') },
                ...options.questions.map((q) => ({
                  value: q.code,
                  label: `${labels.module(q.module)}: ${q.label}`,
                })),
              ]}
            />
          </div>
        )}
        <div className="grid grid-cols-2 gap-2">
          <Label className="col-span-2">{t('reportingPeriod')}</Label>
          <Input
            type="month"
            aria-label={`${t('reportingPeriod')}: ${t('from')}`}
            value={month(search.periodFrom)}
            onChange={(e) =>
              set({ periodFrom: e.target.value ? `${e.target.value}-01` : undefined })
            }
          />
          <Input
            type="month"
            aria-label={`${t('reportingPeriod')}: ${t('to')}`}
            value={month(search.periodTo)}
            onChange={(e) => set({ periodTo: e.target.value ? `${e.target.value}-01` : undefined })}
          />
        </div>
        <div className="grid gap-1.5">
          <Label htmlFor="audit-field">{t('changedField')}</Label>
          <Input
            id="audit-field"
            placeholder={t('changedFieldPlaceholder')}
            defaultValue={search.changedField ?? ''}
            onBlur={(e) => set({ changedField: e.target.value.trim() || undefined })}
          />
        </div>
        <div className="grid gap-1.5">
          <Label htmlFor="audit-source">{t('source')}</Label>
          <SimpleSelect
            id="audit-source"
            value={search.source?.[0] ?? ''}
            onChange={(value) => set({ source: one(value) })}
            options={[
              { value: '', label: t('anySource') },
              ...SOURCES.map((s) => ({ value: s, label: labels.source(s) })),
            ]}
          />
        </div>
        <div className="grid grid-cols-[1fr_1fr] gap-2">
          <Label className="col-span-2">{t('record')}</Label>
          <SimpleSelect
            aria-label={t('record')}
            value={search.objectType ?? ''}
            onChange={(value) => set({ objectType: value || undefined })}
            options={[
              { value: '', label: t('anyRecordType') },
              ...recordTypes.map((r) => ({ value: r, label: labels.objectType(r) })),
            ]}
          />
          <Input
            aria-label={t('recordId')}
            placeholder={t('recordId')}
            defaultValue={search.objectId ?? ''}
            onBlur={(e) => set({ objectId: e.target.value.trim() || undefined })}
          />
        </div>
      </PopoverContent>
    </Popover>
  )
}

export function FilterChips({
  chips,
  onRemove,
  onClear,
}: {
  chips: Chip[]
  onRemove: (chip: Chip) => void
  onClear: () => void
}) {
  const t = useTranslations('audit')
  if (!chips.length) return null
  return (
    <div className="mb-4 flex flex-wrap items-center gap-1.5 text-sm">
      <span className="text-muted-foreground">{t('activeFilters')}</span>
      {chips.map((chip) => (
        <Badge
          key={chip.key}
          className="h-7 gap-1 bg-accent pr-0.5 pl-3 text-sm font-normal text-accent-foreground"
        >
          {chip.label}
          <Button
            variant="ghost"
            size="icon-xs"
            onClick={() => onRemove(chip)}
            aria-label={t('removeSpecificFilter', { filter: chip.label })}
            className="rounded-full hover:bg-background/60"
          >
            <X aria-hidden />
          </Button>
        </Badge>
      ))}
      <Button variant="link" size="sm" onClick={onClear}>
        {t('clearAll')}
      </Button>
    </div>
  )
}

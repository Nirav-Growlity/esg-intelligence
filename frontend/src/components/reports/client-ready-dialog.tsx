import { zodResolver } from '@hookform/resolvers/zod'
import { Controller, useForm, useWatch } from 'react-hook-form'
import { useLocale, useTranslations } from 'use-intl'

import { useReportsClientReadyOptions } from '@/api/generated/reports/reports'
import type { FinancialYearOut, SiteListRow } from '@/api/generated/model'
import { MultiSearchSelect } from '@/components/search-select'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Field, FieldError, FieldLabel, FieldLegend, FieldSet } from '@/components/ui/field'
import { Skeleton } from '@/components/ui/skeleton'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { errorMessage } from '@/lib/errors'
import {
  type ClientReadyValues,
  clientReadySchema,
  FORMATS,
  generateRequest,
  MAX_YEARS,
  type ReportFormat,
  runClientReady,
  useClientReadyRun,
} from '@/lib/reports/client-ready'
import { cn } from '@/lib/utils'

/** The summary report popup (GenerateReportPopup.tsx): sites, Scope 3 method for an org on both,
 * one to four financial years and the format. Generating closes it; the toast carries on. */
export function ClientReadyDialog({
  open,
  onOpenChange,
  sites,
  initialSiteIds,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  sites: SiteListRow[]
  /** The page's own selection; none means every site. */
  initialSiteIds: string[]
}) {
  const t = useTranslations('reports.clientReady')
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="gap-5 sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{t('title')}</DialogTitle>
        </DialogHeader>
        <ClientReadyForm
          sites={sites}
          initialSiteIds={initialSiteIds}
          onDone={() => onOpenChange(false)}
        />
      </DialogContent>
    </Dialog>
  )
}

function ClientReadyForm({
  sites,
  initialSiteIds,
  onDone,
}: {
  sites: SiteListRow[]
  initialSiteIds: string[]
  onDone: () => void
}) {
  const t = useTranslations('reports.clientReady')
  const locale = useLocale()
  const running = useClientReadyRun((state) => state.format) !== null
  const allSiteIds = sites.map((site) => site.id)
  const form = useForm<ClientReadyValues>({
    resolver: zodResolver(
      clientReadySchema({
        selectSite: t('selectSite'),
        selectYear: t('selectYear'),
        maxYears: t('maxYears'),
      }),
    ),
    defaultValues: {
      siteIds: initialSiteIds.length ? initialSiteIds : allSiteIds,
      financialYears: [],
      scope3Selection: 'defra',
      format: 'pptx',
    },
  })
  const { errors } = form.formState
  const siteIds = useWatch({ control: form.control, name: 'siteIds' })
  const picked = useWatch({ control: form.control, name: 'financialYears' })
  const options = useReportsClientReadyOptions(
    { siteIds: siteIds.join(',') },
    { query: { enabled: siteIds.length > 0 } },
  )
  const orgSelection = options.data?.scope3Selection ?? 'both'

  const submit = form.handleSubmit((values) => {
    const label = t(values.format)
    onDone()
    void runClientReady(generateRequest(values, { allSiteIds, orgSelection, locale }), {
      generating: t('generatingToast', { label }),
      success: t('downloadSuccess', { label }),
      failed: t('generateError', { label }),
      timedOut: t('timedOut', { label }),
    })
  })

  return (
    <form className="grid gap-5" onSubmit={(event) => void submit(event)} noValidate>
      <Field data-invalid={!!errors.siteIds}>
        <FieldLabel htmlFor="client-ready-sites">{t('sites')}</FieldLabel>
        <Controller
          control={form.control}
          name="siteIds"
          render={({ field }) => (
            <MultiSearchSelect
              id="client-ready-sites"
              value={field.value}
              onChange={(next) => {
                field.onChange(next)
                // Years depend on the sites, so a new choice starts over (GenerateReportPopup.tsx:83).
                form.setValue('financialYears', [])
              }}
              options={sites.map((site) => ({ value: site.id, label: site.name }))}
              placeholder={t('selectSites')}
              emptyText={t('noSites')}
              invalid={!!errors.siteIds}
            />
          )}
        />
        <FieldError errors={[errors.siteIds]} />
      </Field>

      {orgSelection === 'both' && (
        <FieldSet className="gap-2">
          <FieldLegend variant="label" className="mb-0">
            {t('scope3Methodology')}
          </FieldLegend>
          <Controller
            control={form.control}
            name="scope3Selection"
            render={({ field }) => (
              <ToggleGroup
                aria-label={t('scope3Methodology')}
                variant="outline"
                spacing={0}
                value={[field.value]}
                onValueChange={(next) => {
                  if (next[0] === 'defra' || next[0] === 'ghg_protocol') field.onChange(next[0])
                }}
              >
                <ToggleGroupItem value="defra" className="px-4">
                  {t('defra')}
                </ToggleGroupItem>
                <ToggleGroupItem value="ghg_protocol" className="px-4">
                  {t('ghgProtocol')}
                </ToggleGroupItem>
              </ToggleGroup>
            )}
          />
        </FieldSet>
      )}

      <FieldSet data-invalid={!!errors.financialYears} className="gap-2">
        <FieldLegend
          variant="label"
          className="mb-0 flex w-full items-baseline justify-between gap-3"
        >
          <span>{t('financialYears')}</span>
          <span className="text-xs font-normal text-muted-foreground tabular-nums">
            {t('selectedCount', { count: picked.length })}
          </span>
        </FieldLegend>
        <Controller
          control={form.control}
          name="financialYears"
          render={({ field }) => (
            <YearList
              loading={siteIds.length > 0 && options.isPending}
              error={options.isError ? errorMessage(options.error, t('yearsFailed')) : null}
              years={siteIds.length > 0 ? (options.data?.financialYears ?? []) : []}
              value={field.value}
              invalid={!!errors.financialYears}
              onChange={field.onChange}
            />
          )}
        />
        <FieldError errors={[errors.financialYears]} />
      </FieldSet>

      <FieldSet className="gap-2">
        <FieldLegend variant="label" className="mb-0">
          {t('format')}
        </FieldLegend>
        <Controller
          control={form.control}
          name="format"
          render={({ field }) => (
            <ToggleGroup
              aria-label={t('format')}
              variant="outline"
              spacing={0}
              value={[field.value]}
              onValueChange={(next) => {
                const format = FORMATS.find((f) => f === next[0])
                if (format) field.onChange(format satisfies ReportFormat)
              }}
            >
              {FORMATS.map((format) => (
                <ToggleGroupItem key={format} value={format} className="px-4">
                  {t(format)}
                </ToggleGroupItem>
              ))}
            </ToggleGroup>
          )}
        />
      </FieldSet>

      <DialogFooter>
        <Button type="button" variant="outline" onClick={onDone}>
          {t('cancel')}
        </Button>
        <Button type="submit" disabled={running}>
          {t('generate')}
        </Button>
      </DialogFooter>
    </form>
  )
}

function YearList({
  loading,
  error,
  years,
  value,
  invalid,
  onChange,
}: {
  loading: boolean
  error: string | null
  years: FinancialYearOut[]
  value: number[]
  invalid: boolean
  onChange: (next: number[]) => void
}) {
  const t = useTranslations('reports.clientReady')
  const box = 'max-h-60 overflow-y-auto rounded-[10px] border'
  if (loading) {
    return (
      <div className={cn(box, 'grid gap-3 p-3')} aria-hidden>
        {Array.from({ length: 3 }, (_, i) => (
          <Skeleton key={i} className="h-9 w-full" />
        ))}
      </div>
    )
  }
  if (error) {
    return <p className={cn(box, 'px-3 py-4 text-sm text-destructive')}>{error}</p>
  }
  if (years.length === 0) {
    return <p className={cn(box, 'px-3 py-4 text-sm text-muted-foreground')}>{t('noYearsFound')}</p>
  }
  const full = value.length >= MAX_YEARS
  return (
    <ul className={cn(box, 'divide-y', invalid && 'border-destructive')}>
      {years.map((year) => {
        const checked = value.includes(year.startYear)
        const disabled = !checked && full
        return (
          <li key={year.startYear}>
            <label
              className={cn(
                'flex items-center gap-3 px-3 py-2.5 transition-colors',
                disabled ? 'cursor-not-allowed opacity-50' : 'cursor-pointer hover:bg-muted/60',
                checked && 'bg-accent/60',
              )}
            >
              <Checkbox
                checked={checked}
                disabled={disabled}
                onCheckedChange={(next) =>
                  onChange(
                    next
                      ? [...value, year.startYear].sort((a, b) => a - b)
                      : value.filter((y) => y !== year.startYear),
                  )
                }
              />
              <span className="grid min-w-0 gap-0.5">
                <span className="text-sm font-medium">{year.label}</span>
                <span className="text-xs text-muted-foreground">
                  {year.isComplete ? t('complete') : year.periodLabel}
                </span>
              </span>
            </label>
          </li>
        )
      })}
    </ul>
  )
}

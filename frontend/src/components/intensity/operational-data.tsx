import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { Controller, useForm, useWatch } from 'react-hook-form'
import { toast } from 'sonner'
import { useLocale, useTranslations } from 'use-intl'

import {
  getIntensityOrgMetricsQueryKey,
  getIntensityOrgQueryKey,
  useIntensityCreateOrgMetrics,
  useIntensityOrgMetrics,
  useIntensityUpdateOrgMetrics,
} from '@/api/generated/intensity/intensity'
import type { OrgMetricRow } from '@/api/generated/model'
import { YearPicker } from '@/components/period-panel'
import { SimpleSelect } from '@/components/simple-select'
import { Button } from '@/components/ui/button'
import { Field, FieldError, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { errorMessage } from '@/lib/errors'
import { type Amount, AMOUNTS, unitField, yearChange } from '@/lib/intensity/operational'
import {
  CURRENCIES,
  type PeriodKind,
  periodKind,
  periodStart,
  PRODUCTION_UNITS,
  storedField,
  yearLabel,
  yearOptions,
} from '@/lib/intensity/metrics'
import { onEscape } from '@/lib/keys'
import { useSession } from '@/lib/session'

const LABELS = {
  revenue: 'revenue',
  turnover: 'turnover',
  pppAdjustedRevenue: 'pppRevenue',
  facilityAreaSqm: 'facilityArea',
  employeeCount: 'employeeCount',
  productionOutput: 'productionOutput',
} as const satisfies Record<Amount, string>

// Today's form state starts at "USD" and "Unit", so both are always sent (O3).
const currencyOf = (row: OrgMetricRow | null) => row?.revenueCurrency ?? 'USD'
const productionUnitOf = (row: OrgMetricRow | null) => row?.productionUnit ?? 'Unit'

/** Settings > Operational Data (intensity.md S2, O3-O5): the org's denominators for a calendar
 * or financial year, entered independently of the org's measurement setting. Each figure is a
 * tile beside last year's, opened to change it (ADR 0035). */
export function OperationalData() {
  const t = useTranslations('intensity')
  const tc = useTranslations('app.common')
  const session = useSession()
  const [kind, setKind] = useState<PeriodKind>(() =>
    periodKind(undefined, session.org?.measurementYear ?? ''),
  )
  const [year, setYear] = useState(() => new Date().getFullYear())
  const start = periodStart(year, kind)
  const before = periodStart(year - 1, kind)
  const metric = useIntensityOrgMetrics({ year: start.reportingYear, month: start.reportingMonth })
  const last = useIntensityOrgMetrics({ year: before.reportingYear, month: before.reportingMonth })
  const options = yearOptions(kind === 'fy')

  const changeKind = (next: PeriodKind) => {
    if (next === kind) return
    setKind(next)
    if (!yearOptions(next === 'fy').some((o) => o.value === String(year))) {
      setYear(new Date().getFullYear())
    }
  }

  return (
    <div className="grid gap-5">
      <div className="flex flex-wrap items-center gap-3">
        <span className="font-medium">{t('reportingYear')}</span>
        <YearPicker
          label={t('reportingYear')}
          value={String(year)}
          onChange={(value) => setYear(Number(value))}
          options={options}
          kinds={{
            value: kind,
            options: [
              { value: 'cy', label: t('calendarYear') },
              { value: 'fy', label: t('financialYear') },
            ],
            onChange: changeKind,
          }}
        />
      </div>
      {metric.data ? (
        <Tiles
          // Another period starts with every tile closed.
          key={`${start.reportingYear}-${start.reportingMonth}`}
          row={metric.data.metric}
          last={last.data?.metric ?? null}
          lastLabel={yearLabel(year - 1, kind === 'fy')}
          start={start}
        />
      ) : metric.isError ? (
        <p className="text-destructive">{tc('loadFailed')}</p>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3" aria-hidden>
          {AMOUNTS.map((name) => (
            <Skeleton key={name} className="h-32 rounded-xl" />
          ))}
        </div>
      )}
    </div>
  )
}

interface TilesProps {
  row: OrgMetricRow | null
  last: OrgMetricRow | null
  lastLabel: string
  start: ReturnType<typeof periodStart>
}

/** What the open tile holds that isn't saved yet. */
interface Draft {
  changed: boolean
  currency: string
}

function Tiles({ row, last, lastLabel, start }: TilesProps) {
  const [editing, setEditing] = useState<Amount | null>(null)
  const [draft, setDraft] = useState<Draft | null>(null)
  // One currency is stored for all the money figures, so picking another shows on each of them.
  const shown =
    row && draft && draft.currency !== currencyOf(row)
      ? { ...row, revenueCurrency: draft.currency }
      : row
  const close = () => {
    setEditing(null)
    setDraft(null)
  }
  return (
    <div className="grid items-start gap-3 sm:grid-cols-2 lg:grid-cols-3">
      {AMOUNTS.map((name) =>
        name === editing ? (
          <TileForm
            key={name}
            name={name}
            row={row}
            start={start}
            onDraft={setDraft}
            onDone={close}
          />
        ) : (
          <Tile
            key={name}
            name={name}
            row={shown}
            last={last}
            lastLabel={lastLabel}
            // Opening another tile would drop what is typed in this one.
            disabled={draft?.changed ?? false}
            onEdit={() => setEditing(name)}
          />
        ),
      )}
    </div>
  )
}

function Tile({
  name,
  row,
  last,
  lastLabel,
  disabled,
  onEdit,
}: Omit<TilesProps, 'start'> & { name: Amount; disabled: boolean; onEdit: () => void }) {
  const t = useTranslations('intensity.operationalData')
  const tc = useTranslations('app.common')
  const tUnits = useTranslations('intensity.productionUnits')
  const locale = useLocale()
  const number = (value: string) =>
    new Intl.NumberFormat(locale, { maximumFractionDigits: 10 }).format(Number(value))
  const unit = (from: OrgMetricRow | null) => {
    const field = unitField(name)
    if (field === 'revenueCurrency') return t('millions', { currency: currencyOf(from) })
    return field === 'productionUnit' ? tUnits(productionUnitOf(from)) : ''
  }
  const value = storedField(row?.[name])
  const lastValue = storedField(last?.[name])
  const change = yearChange(name, row, last)
  return (
    <button
      type="button"
      disabled={disabled}
      onClick={onEdit}
      className="grid min-h-32 content-between gap-3 rounded-xl border bg-card p-4 text-left transition-[border-color,opacity] outline-none focus-visible:ring-3 focus-visible:ring-ring/50 enabled:hover:border-foreground/25 disabled:opacity-60"
    >
      <span className="text-xs text-pretty text-muted-foreground">{t(LABELS[name])}</span>
      <span className="grid gap-1">
        {value ? (
          <span className="flex flex-wrap items-baseline gap-x-1.5">
            <span className="text-xl font-medium tracking-[-0.015em] break-all tabular-nums">
              {number(value)}
            </span>
            <span className="text-xs text-muted-foreground">{unit(row)}</span>
          </span>
        ) : (
          <span className="text-xl font-medium text-muted-foreground">{tc('add')}</span>
        )}
        {lastValue && (
          <span className="flex flex-wrap gap-x-2 text-xs text-muted-foreground tabular-nums">
            <span>
              {lastLabel}: {number(lastValue)} {unit(last)}
            </span>
            {change !== null && (
              <span>
                {new Intl.NumberFormat(locale, {
                  style: 'percent',
                  maximumFractionDigits: 1,
                  signDisplay: 'exceptZero',
                }).format(change)}
              </span>
            )}
          </span>
        )}
      </span>
    </button>
  )
}

function TileForm({
  name,
  row,
  start,
  onDraft,
  onDone,
}: Pick<TilesProps, 'row' | 'start'> & {
  name: Amount
  onDraft: (draft: Draft) => void
  onDone: () => void
}) {
  const t = useTranslations('intensity.operationalData')
  const tc = useTranslations('app.common')
  const tUnits = useTranslations('intensity.productionUnits')
  const session = useSession()
  const queryClient = useQueryClient()
  const create = useIntensityCreateOrgMetrics()
  const update = useIntensityUpdateOrgMetrics()
  const form = useForm({
    defaultValues: {
      amount: storedField(row?.[name]),
      revenueCurrency: currencyOf(row),
      productionUnit: productionUnitOf(row),
    },
  })
  const { errors, isDirty, isSubmitting } = form.formState
  const currency = useWatch({ control: form.control, name: 'revenueCurrency' })
  // A save on its way counts as well: it closes whichever tile is open when it lands.
  const changed = isDirty || isSubmitting
  useEffect(() => onDraft({ changed, currency }), [onDraft, changed, currency])
  const whole = name === 'employeeCount'
  const field = unitField(name)

  const save = form.handleSubmit(async ({ amount, ...units }) => {
    const value = amount.trim()
    // A figure left out keeps its stored value, an emptied one too (O4 quirk, kept).
    const fields = { ...(value !== '' && { [name]: whole ? Number(value) : value }), ...units }
    try {
      if (row) await update.mutateAsync({ data: { id: row.id, ...fields } })
      else {
        await create.mutateAsync({
          data: { orgId: session.org?.id ?? '', ...start, ...fields },
        })
      }
      // The tile closes on the saved figures, so the next one starts from this currency and unit.
      await queryClient.invalidateQueries({ queryKey: getIntensityOrgMetricsQueryKey() })
      await queryClient.invalidateQueries({ queryKey: getIntensityOrgQueryKey() })
      toast.success(t('saved'))
      onDone()
    } catch (error) {
      toast.error(errorMessage(error, t('failed')))
    }
  })

  return (
    <form
      className="grid min-h-32 content-between gap-3 rounded-xl border border-primary bg-card p-4 ring-1 ring-primary"
      onSubmit={(e) => void save(e)}
      onKeyDown={onEscape(() => !isSubmitting && onDone())}
      noValidate
    >
      <Field data-invalid={!!errors.amount}>
        <FieldLabel
          htmlFor={`operational-${name}`}
          className="text-xs font-normal text-pretty text-muted-foreground"
        >
          {t(LABELS[name])}
        </FieldLabel>
        <Input
          id={`operational-${name}`}
          type="number"
          inputMode={whole ? 'numeric' : 'decimal'}
          step={whole ? 1 : 'any'}
          min={0}
          autoFocus
          className="text-right tabular-nums"
          aria-invalid={!!errors.amount}
          {...form.register('amount', {
            validate: (value) => {
              if (value.trim() === '') return true
              const number = Number(value)
              if (!Number.isFinite(number) || number < 0) return t('invalid')
              if (whole && !Number.isInteger(number)) return t('wholeNumber')
              return true
            },
          })}
        />
        <FieldError errors={[errors.amount]} />
      </Field>
      {field && (
        <Controller
          control={form.control}
          name={field}
          render={({ field: choice }) => (
            <SimpleSelect
              aria-label={t(field === 'productionUnit' ? 'productionUnit' : 'currency')}
              value={choice.value}
              onChange={choice.onChange}
              options={(field === 'productionUnit' ? PRODUCTION_UNITS : CURRENCIES).map(
                (value) => ({
                  value,
                  label:
                    field === 'productionUnit' ? tUnits(value) : t('millions', { currency: value }),
                }),
              )}
            />
          )}
        />
      )}
      <div className="flex gap-2">
        <Button type="submit" pending={isSubmitting}>
          {isSubmitting ? tc('saving') : tc('save')}
        </Button>
        <Button variant="outline" disabled={isSubmitting} onClick={onDone}>
          {tc('cancel')}
        </Button>
      </div>
    </form>
  )
}

import { useQueryClient } from '@tanstack/react-query'
import { useRef, useState } from 'react'
import { Controller, useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import {
  getIntensityOrgMetricsQueryKey,
  getIntensityOrgQueryKey,
  useIntensityCreateOrgMetrics,
  useIntensityOrgMetrics,
  useIntensityUpdateOrgMetrics,
} from '@/api/generated/intensity/intensity'
import type { OrgMetricRow } from '@/api/generated/model'
import { SimpleSelect } from '@/components/simple-select'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Field, FieldError, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { errorMessage } from '@/lib/errors'
import {
  CURRENCIES,
  type PeriodKind,
  periodKind,
  periodStart,
  PRODUCTION_UNITS,
  storedField,
  yearOptions,
} from '@/lib/intensity/metrics'
import { pulse } from '@/lib/motion'
import { useSession } from '@/lib/session'

const AMOUNTS = [
  'revenue',
  'turnover',
  'pppAdjustedRevenue',
  'facilityAreaSqm',
  'employeeCount',
  'productionOutput',
] as const
type Amount = (typeof AMOUNTS)[number]

type Values = Record<Amount, string> & { revenueCurrency: string; productionUnit: string }

// Today's form state starts at "USD" and "Unit", so both are always sent (O3).
function valuesFrom(row: OrgMetricRow | null | undefined): Values {
  return {
    revenue: storedField(row?.revenue),
    turnover: storedField(row?.turnover),
    pppAdjustedRevenue: storedField(row?.pppAdjustedRevenue),
    facilityAreaSqm: storedField(row?.facilityAreaSqm),
    employeeCount: storedField(row?.employeeCount),
    productionOutput: storedField(row?.productionOutput),
    revenueCurrency: row?.revenueCurrency ?? 'USD',
    productionUnit: row?.productionUnit ?? 'Unit',
  }
}

/** Settings > Operational Data (intensity.md S2, O3-O5): the org's denominators for a calendar
 * or financial year, entered independently of the org's measurement setting. */
export function OperationalDataTab() {
  const t = useTranslations('intensity')
  const session = useSession()
  const [kind, setKind] = useState<PeriodKind>(() =>
    periodKind(undefined, session.org?.measurementYear ?? ''),
  )
  const [year, setYear] = useState(() => new Date().getFullYear())
  const start = periodStart(year, kind)
  const metric = useIntensityOrgMetrics({ year: start.reportingYear, month: start.reportingMonth })
  const options = yearOptions(kind === 'fy')

  const changeKind = (next: PeriodKind) => {
    if (next === kind) return
    setKind(next)
    if (!yearOptions(next === 'fy').some((o) => o.value === String(year))) {
      setYear(new Date().getFullYear())
    }
  }

  return (
    <Card className="max-w-4xl">
      <CardContent className="grid gap-6">
        <div className="flex flex-wrap items-center gap-3">
          <span className="text-sm font-medium">{t('reportingYear')}</span>
          <ToggleGroup
            aria-label={t('reportingYear')}
            variant="outline"
            size="sm"
            spacing={0}
            value={[kind]}
            onValueChange={(next) => {
              const picked = next[0]
              if (picked === 'cy' || picked === 'fy') changeKind(picked)
            }}
          >
            <ToggleGroupItem value="cy" className="px-3">
              {t('calendarYear')}
            </ToggleGroupItem>
            <ToggleGroupItem value="fy" className="px-3">
              {t('financialYear')}
            </ToggleGroupItem>
          </ToggleGroup>
          <SimpleSelect
            aria-label={t('reportingYear')}
            value={String(year)}
            onChange={(value) => setYear(Number(value))}
            options={options}
            className="w-32"
          />
        </div>
        {metric.data ? (
          <OperationalDataForm
            // A new period starts a fresh form with that period's stored figures.
            key={`${start.reportingYear}-${start.reportingMonth}`}
            row={metric.data.metric}
            start={start}
          />
        ) : (
          <div className="grid gap-4 sm:grid-cols-2" aria-hidden>
            {Array.from({ length: 8 }, (_, i) => (
              <div key={i} className="grid gap-2">
                <Skeleton className="h-4 w-32" />
                <Skeleton className="h-8 w-full" />
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  )
}

function OperationalDataForm({
  row,
  start,
}: {
  row: OrgMetricRow | null
  start: ReturnType<typeof periodStart>
}) {
  const t = useTranslations('intensity.operationalData')
  const tUnits = useTranslations('intensity.productionUnits')
  const session = useSession()
  const queryClient = useQueryClient()
  const create = useIntensityCreateOrgMetrics()
  const update = useIntensityUpdateOrgMetrics()
  const form = useForm<Values>({ defaultValues: valuesFrom(row) })
  const { errors, isSubmitting } = form.formState
  const [id, setId] = useState(row?.id ?? null)
  const saveButton = useRef<HTMLButtonElement>(null)

  const save = async (values: Values) => {
    // An emptied box is left out, so it keeps its stored value (O4 quirk, kept).
    const amounts = Object.fromEntries(
      AMOUNTS.filter((name) => values[name].trim() !== '').map((name) => [
        name,
        name === 'employeeCount' ? Number(values[name]) : values[name].trim(),
      ]),
    )
    const fields = {
      ...amounts,
      revenueCurrency: values.revenueCurrency,
      productionUnit: values.productionUnit,
    }
    try {
      if (id) {
        await update.mutateAsync({ data: { id, ...fields } })
      } else {
        const { result } = await create.mutateAsync({
          data: { orgId: session.org?.id ?? '', ...start, ...fields },
        })
        if (result.id) setId(result.id)
      }
      await queryClient.invalidateQueries({ queryKey: getIntensityOrgMetricsQueryKey() })
      await queryClient.invalidateQueries({ queryKey: getIntensityOrgQueryKey() })
      toast.success(t('saved'))
      pulse(saveButton.current)
    } catch (error) {
      toast.error(errorMessage(error, t('failed')))
    }
  }

  const amount = (name: Amount, label: string) => {
    const whole = name === 'employeeCount'
    return (
      <Field data-invalid={!!errors[name]}>
        <FieldLabel htmlFor={`operational-${name}`}>{label}</FieldLabel>
        <Input
          id={`operational-${name}`}
          type="number"
          inputMode={whole ? 'numeric' : 'decimal'}
          step={whole ? 1 : 'any'}
          min={0}
          className="text-right tabular-nums"
          aria-invalid={!!errors[name]}
          {...form.register(name, {
            validate: (value) => {
              if (value.trim() === '') return true
              const number = Number(value)
              if (!Number.isFinite(number) || number < 0) return t('invalid')
              if (whole && !Number.isInteger(number)) return t('wholeNumber')
              return true
            },
          })}
        />
        <FieldError errors={[errors[name]]} />
      </Field>
    )
  }

  const choice = (name: 'revenueCurrency' | 'productionUnit', label: string, items: string[]) => (
    <Field>
      <FieldLabel htmlFor={`operational-${name}`}>{label}</FieldLabel>
      <Controller
        control={form.control}
        name={name}
        render={({ field }) => (
          <SimpleSelect
            id={`operational-${name}`}
            value={field.value}
            onChange={field.onChange}
            options={items.map((value) => ({
              value,
              label: name === 'productionUnit' ? tUnits(value) : value,
            }))}
          />
        )}
      />
    </Field>
  )

  return (
    <form
      className="grid gap-4 sm:grid-cols-2"
      onSubmit={(e) => void form.handleSubmit(save)(e)}
      noValidate
    >
      {amount('revenue', t('revenue'))}
      {choice('revenueCurrency', t('currency'), [...CURRENCIES])}
      {amount('turnover', t('turnover'))}
      {amount('pppAdjustedRevenue', t('pppRevenue'))}
      {amount('facilityAreaSqm', t('facilityArea'))}
      {amount('employeeCount', t('employeeCount'))}
      {amount('productionOutput', t('productionOutput'))}
      {choice('productionUnit', t('productionUnit'), [...PRODUCTION_UNITS])}
      <div className="sm:col-span-2">
        <Button ref={saveButton} type="submit" pending={isSubmitting}>
          {isSubmitting ? t('saving') : t('save')}
        </Button>
      </div>
    </form>
  )
}

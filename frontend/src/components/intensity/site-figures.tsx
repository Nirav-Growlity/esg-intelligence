import { useQueryClient } from '@tanstack/react-query'
import { BadgeCheck, Pencil, Plus, Trash2 } from 'lucide-react'
import { useRef, useState } from 'react'
import { Controller, useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { useFormatter, useLocale, useTranslations } from 'use-intl'

import { ApiError } from '@/api/fetcher'
import {
  getIntensitySiteMetricsQueryKey,
  getIntensitySiteQueryKey,
  useIntensityCreateSiteMetrics,
  useIntensityDeleteSiteMetrics,
  useIntensitySiteMetrics,
  useIntensityUpdateSiteMetrics,
  useIntensityVerifySiteMetrics,
} from '@/api/generated/intensity/intensity'
import type { SiteMetricRow } from '@/api/generated/model'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { SimpleSelect } from '@/components/simple-select'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Field, FieldError, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { errorMessage } from '@/lib/errors'
import { CURRENCIES, PRODUCTION_UNITS } from '@/lib/intensity/metrics'
import { calendarYears, monthRows } from '@/lib/intensity/site'
import { pulse } from '@/lib/motion'
import { useSession } from '@/lib/session'

const AMOUNTS = [
  'revenue',
  'turnover',
  'pppAdjustedRevenue',
  'employeeCount',
  'productionOutput',
] as const
type Amount = (typeof AMOUNTS)[number]
type Values = Record<Amount, string> & { revenueCurrency: string; productionUnit: string }

const text = (value: string | number | null | undefined) =>
  value === null || value === undefined ? '' : String(value)

function useMonthName() {
  const format = useFormatter()
  return (month: number) => format.dateTime(new Date(2000, month - 1, 1), { month: 'long' })
}

/** A site's monthly operating figures (today's /api/operational-metrics), the denominators of its
 * intensity: one row per calendar month, added, edited, deleted and, by the org admin,
 * verified. */
export function SiteFigures({ siteId }: { siteId: string }) {
  const t = useTranslations('intensity.siteFigures')
  const session = useSession()
  const locale = useLocale()
  const monthName = useMonthName()
  const queryClient = useQueryClient()
  const [year, setYear] = useState(() => new Date().getFullYear())
  const [editing, setEditing] = useState<{ month: number; row: SiteMetricRow | null } | null>(null)
  const [deleting, setDeleting] = useState<{ month: number; row: SiteMetricRow } | null>(null)
  const rows = useRef<HTMLDivElement>(null)
  const query = useIntensitySiteMetrics({ siteId, year })
  const remove = useIntensityDeleteSiteMetrics()
  const verify = useIntensityVerifySiteMetrics()
  const canVerify = session.user.role === 'org_admin'
  const amount = new Intl.NumberFormat(locale, { maximumFractionDigits: 4 })
  const shownAmount = (value: string | number | null) =>
    value === null ? '—' : amount.format(Number(value))

  const refresh = async () => {
    await queryClient.invalidateQueries({ queryKey: getIntensitySiteMetricsQueryKey() })
    await queryClient.invalidateQueries({ queryKey: getIntensitySiteQueryKey() })
  }

  // The verify button gives way to a badge, so the row it sat in takes the pulse.
  const verifyRow = async (row: SiteMetricRow, line: Element | null) => {
    try {
      await verify.mutateAsync({ data: { id: row.id } })
      await refresh()
      toast.success(t('verifiedDone'))
      pulse(line)
    } catch (error) {
      toast.error(errorMessage(error, t('failed')))
    }
  }

  if (query.error instanceof ApiError && query.error.status === 404) {
    return <p className="text-sm text-muted-foreground">{t('notFound')}</p>
  }

  return (
    <div className="grid gap-4">
      <div className="flex items-center gap-2">
        <span className="text-sm text-muted-foreground">{t('year')}</span>
        <SimpleSelect
          aria-label={t('year')}
          value={String(year)}
          onChange={(value) => setYear(Number(value))}
          options={calendarYears().map((y) => ({ value: String(y), label: String(y) }))}
          className="w-28"
        />
      </div>
      {query.isError ? (
        <div className="flex items-center gap-3 text-sm">
          <span className="text-muted-foreground">{t('loadFailed')}</span>
          <Button variant="outline" size="sm" onClick={() => void query.refetch()}>
            {t('retry')}
          </Button>
        </div>
      ) : (
        <div ref={rows} className="overflow-x-auto rounded-lg border">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>{t('month')}</TableHead>
                <TableHead className="text-right">{t('revenue')}</TableHead>
                <TableHead className="text-right">{t('turnover')}</TableHead>
                <TableHead className="text-right">{t('pppRevenue')}</TableHead>
                <TableHead className="text-right">{t('employees')}</TableHead>
                <TableHead className="text-right">{t('production')}</TableHead>
                <TableHead>{t('status')}</TableHead>
                <TableHead className="text-right">
                  <span className="sr-only">{t('actions')}</span>
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {!query.data
                ? Array.from({ length: 12 }, (_, i) => (
                    <TableRow key={i}>
                      <TableCell colSpan={8}>
                        <Skeleton className="h-5 w-full" />
                      </TableCell>
                    </TableRow>
                  ))
                : monthRows(year, query.data.items).map(({ month, row }) => (
                    <TableRow key={month} data-month={month}>
                      <TableCell className="font-medium">{monthName(month)}</TableCell>
                      {row ? (
                        <>
                          <TableCell className="text-right tabular-nums">
                            {shownAmount(row.revenue)}
                            {row.revenue !== null && row.revenueCurrency && (
                              <span className="ml-1 text-xs text-muted-foreground">
                                {row.revenueCurrency}
                              </span>
                            )}
                          </TableCell>
                          <TableCell className="text-right tabular-nums">
                            {shownAmount(row.turnover)}
                          </TableCell>
                          <TableCell className="text-right tabular-nums">
                            {shownAmount(row.pppAdjustedRevenue)}
                          </TableCell>
                          <TableCell className="text-right tabular-nums">
                            {shownAmount(row.employeeCount)}
                          </TableCell>
                          <TableCell className="text-right tabular-nums">
                            {shownAmount(row.productionOutput)}
                            {row.productionOutput !== null && row.productionUnit && (
                              <span className="ml-1 text-xs text-muted-foreground">
                                {row.productionUnit}
                              </span>
                            )}
                          </TableCell>
                          <TableCell>
                            {row.verified ? (
                              <Badge variant="secondary">
                                <BadgeCheck data-icon="inline-start" />
                                {t('verified')}
                              </Badge>
                            ) : (
                              <span className="text-xs text-muted-foreground">
                                {t('unverified')}
                              </span>
                            )}
                          </TableCell>
                          <TableCell>
                            <div className="flex justify-end gap-1">
                              {canVerify && !row.verified && (
                                <Button
                                  variant="ghost"
                                  size="sm"
                                  disabled={verify.isPending}
                                  pending={verify.isPending && verify.variables.data.id === row.id}
                                  onClick={(e) =>
                                    void verifyRow(row, e.currentTarget.closest('tr'))
                                  }
                                >
                                  {t('verify')}
                                </Button>
                              )}
                              <Button
                                variant="ghost"
                                size="icon-sm"
                                aria-label={t('edit')}
                                onClick={() => setEditing({ month, row })}
                              >
                                <Pencil />
                              </Button>
                              <Button
                                variant="ghost"
                                size="icon-sm"
                                aria-label={t('delete')}
                                onClick={() => setDeleting({ month, row })}
                              >
                                <Trash2 />
                              </Button>
                            </div>
                          </TableCell>
                        </>
                      ) : (
                        <>
                          <TableCell colSpan={6} className="text-muted-foreground">
                            {t('empty')}
                          </TableCell>
                          <TableCell>
                            <div className="flex justify-end">
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={() => setEditing({ month, row: null })}
                              >
                                <Plus data-icon="inline-start" />
                                {t('add')}
                              </Button>
                            </div>
                          </TableCell>
                        </>
                      )}
                    </TableRow>
                  ))}
            </TableBody>
          </Table>
        </div>
      )}
      <FiguresDialog
        key={editing ? `${year}-${editing.month}` : 'closed'}
        siteId={siteId}
        year={year}
        target={editing}
        title={editing ? t('editMonth', { month: monthName(editing.month), year }) : ''}
        onClose={() => setEditing(null)}
        onSaved={refresh}
        onDone={(month) => pulse(rows.current?.querySelector(`[data-month="${month}"]`))}
      />
      <ConfirmDialog
        open={deleting !== null}
        onOpenChange={(open) => !open && setDeleting(null)}
        title={deleting ? t('deleteTitle', { month: monthName(deleting.month), year }) : ''}
        confirmLabel={t('deleteConfirm')}
        onConfirm={async () => {
          if (!deleting) return true
          try {
            await remove.mutateAsync({ data: { id: deleting.row.id } })
            await refresh()
            toast.success(t('deleted'))
            return true
          } catch (error) {
            toast.error(errorMessage(error, t('failed')))
            return false
          }
        }}
      />
    </div>
  )
}

function FiguresDialog({
  siteId,
  year,
  target,
  title,
  onClose,
  onSaved,
  onDone,
}: {
  siteId: string
  year: number
  target: { month: number; row: SiteMetricRow | null } | null
  title: string
  onClose: () => void
  onSaved: () => Promise<void>
  onDone: (month: number) => void
}) {
  const t = useTranslations('intensity.siteFigures')
  const tUnits = useTranslations('intensity.productionUnits')
  const create = useIntensityCreateSiteMetrics()
  const update = useIntensityUpdateSiteMetrics()
  const row = target?.row ?? null
  const form = useForm<Values>({
    defaultValues: {
      revenue: text(row?.revenue),
      turnover: text(row?.turnover),
      pppAdjustedRevenue: text(row?.pppAdjustedRevenue),
      employeeCount: text(row?.employeeCount),
      productionOutput: text(row?.productionOutput),
      revenueCurrency: row?.revenueCurrency ?? 'USD',
      productionUnit: row?.productionUnit ?? 'Unit',
    },
  })
  const { errors, isSubmitting } = form.formState

  const submit = form.handleSubmit(async (values) => {
    if (!target) return
    const fields: Record<string, string | number | null> = {
      revenueCurrency: values.revenueCurrency,
      productionUnit: values.productionUnit,
    }
    for (const name of AMOUNTS) {
      const value = values[name].trim()
      // An emptied box clears the stored figure on an edit; a new month leaves it out.
      if (value === '') {
        if (row) fields[name] = null
      } else {
        fields[name] = name === 'employeeCount' ? Number(value) : value
      }
    }
    try {
      if (row) {
        await update.mutateAsync({ data: { id: row.id, ...fields } })
      } else {
        await create.mutateAsync({
          data: { siteId, reportingYear: year, reportingMonth: target.month, ...fields },
        })
      }
      await onSaved()
      toast.success(row ? t('updated') : t('saved'))
      onDone(target.month)
      onClose()
    } catch (error) {
      toast.error(errorMessage(error, t('failed')))
    }
  })

  const amount = (name: Amount, label: string) => {
    const whole = name === 'employeeCount'
    return (
      <Field data-invalid={!!errors[name]}>
        <FieldLabel htmlFor={`site-figure-${name}`}>{label}</FieldLabel>
        <Input
          id={`site-figure-${name}`}
          type="number"
          inputMode={whole ? 'numeric' : 'decimal'}
          step={whole ? 1 : 'any'}
          className="text-right tabular-nums"
          aria-invalid={!!errors[name]}
          {...form.register(name, {
            validate: (value) => {
              if (value.trim() === '') return true
              const number = Number(value)
              if (!Number.isFinite(number)) return t('invalid')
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
      <FieldLabel htmlFor={`site-figure-${name}`}>{label}</FieldLabel>
      <Controller
        control={form.control}
        name={name}
        render={({ field }) => (
          <SimpleSelect
            id={`site-figure-${name}`}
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
    <Dialog open={target !== null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
        </DialogHeader>
        <form
          id="site-figures"
          className="grid gap-4 sm:grid-cols-2"
          noValidate
          onSubmit={(e) => void submit(e)}
        >
          {amount('revenue', t('revenue'))}
          {choice('revenueCurrency', t('currency'), [...CURRENCIES])}
          {amount('turnover', t('turnover'))}
          {amount('pppAdjustedRevenue', t('pppRevenue'))}
          {amount('employeeCount', t('employees'))}
          <span aria-hidden className="hidden sm:block" />
          {amount('productionOutput', t('production'))}
          {choice('productionUnit', t('productionUnit'), [...PRODUCTION_UNITS])}
        </form>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            {t('cancel')}
          </Button>
          <Button type="submit" form="site-figures" pending={isSubmitting}>
            {isSubmitting ? t('saving') : t('save')}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

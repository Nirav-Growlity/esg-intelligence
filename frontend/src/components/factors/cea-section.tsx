import { zodResolver } from '@hookform/resolvers/zod'
import { MoreHorizontal, Pencil, Plus, PowerOff } from 'lucide-react'
import { useState } from 'react'
import { Controller, useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { useFormatter, useTranslations } from 'use-intl'
import { z } from 'zod'

import {
  useFactorsCea,
  useFactorsCeaCreate,
  useFactorsCeaDeactivate,
  useFactorsCeaUpdate,
} from '@/api/generated/factors/factors'
import type { CeaRow } from '@/api/generated/model'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { useFactorText, useRefreshFactors } from '@/components/factors/hooks'
import { SimpleSelect } from '@/components/simple-select'
import { TableMessage, TableSkeleton } from '@/components/table-states'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { Field, FieldError, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { Sheet, SheetContent, SheetFooter, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { Textarea } from '@/components/ui/textarea'
import { errorMessage } from '@/lib/errors'
import { ceaDefaults, formatValidity, isDecimalText } from '@/lib/factors'

const MONTHS = Array.from({ length: 12 }, (_, i) => i + 1)

function useMonthName(month: 'short' | 'long') {
  const format = useFormatter()
  return (value: number) => format.dateTime(new Date(2000, value - 1, 1), { month })
}

/** India's CEA grid factors by financial year (factors.md "CEA"). Writes take effect at once. */
export function CeaSection({ canManage }: { canManage: boolean }) {
  const t = useTranslations('factors.cea')
  const tc = useTranslations('app.common')
  const rows = useFactorsCea()
  const factorText = useFactorText(6)
  const shortMonth = useMonthName('short')
  const [editing, setEditing] = useState<CeaRow | 'new' | null>(null)
  const span = canManage ? 5 : 4

  return (
    <section aria-labelledby="cea-title" className="grid gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="cea-title" className="text-base font-medium">
          {t('title')}
        </h2>
        {canManage && (
          <Button variant="outline" onClick={() => setEditing('new')}>
            <Plus data-icon="inline-start" />
            {t('add')}
          </Button>
        )}
      </div>
      <div className="overflow-x-auto rounded-xl border bg-card">
        <Table>
          <TableHeader>
            <TableRow className="bg-muted/50 hover:bg-muted/50">
              <TableHead>{t('period')}</TableHead>
              <TableHead className="text-right">{t('factor')}</TableHead>
              <TableHead>{t('validity')}</TableHead>
              <TableHead>{t('notes')}</TableHead>
              {canManage && (
                <TableHead className="w-12">
                  <span className="sr-only">{tc('actions')}</span>
                </TableHead>
              )}
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.isPending ? (
              <TableSkeleton columns={span} rows={3} />
            ) : rows.isError ? (
              <TableMessage columns={span}>
                {errorMessage(rows.error, tc('loadFailed'))}
              </TableMessage>
            ) : !rows.data.length ? (
              <TableMessage columns={span}>{t('empty')}</TableMessage>
            ) : (
              rows.data.map((row) => (
                <TableRow key={row.id}>
                  <TableCell className="font-medium">{row.periodKey}</TableCell>
                  <TableCell className="text-right tabular-nums">
                    {factorText(row.factor)}
                  </TableCell>
                  <TableCell className="whitespace-nowrap tabular-nums">
                    {formatValidity(row, shortMonth, t('ongoing'))}
                  </TableCell>
                  <TableCell className="max-w-80 whitespace-normal text-muted-foreground">
                    {row.notes}
                  </TableCell>
                  {canManage && (
                    <TableCell className="text-right">
                      <CeaRowActions row={row} onEdit={() => setEditing(row)} />
                    </TableCell>
                  )}
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </div>
      {canManage && <CeaSheet row={editing} onClose={() => setEditing(null)} />}
    </section>
  )
}

function CeaRowActions({ row, onEdit }: { row: CeaRow; onEdit: () => void }) {
  const t = useTranslations('factors.cea')
  const tc = useTranslations('app.common')
  const refresh = useRefreshFactors()
  const deactivate = useFactorsCeaDeactivate()
  const [confirming, setConfirming] = useState(false)

  const confirm = async () => {
    try {
      await deactivate.mutateAsync({ data: { id: row.id } })
      toast.success(t('deactivated'))
      await refresh()
      return true
    } catch (error) {
      toast.error(errorMessage(error, tc('somethingWrong')))
      return false
    }
  }

  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger
          render={<Button variant="ghost" size="icon-sm" />}
          aria-label={`${tc('actions')}: ${row.periodKey}`}
        >
          <MoreHorizontal />
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="w-40">
          <DropdownMenuItem onClick={onEdit}>
            <Pencil />
            {tc('edit')}
          </DropdownMenuItem>
          <DropdownMenuItem variant="destructive" onClick={() => setConfirming(true)}>
            <PowerOff />
            {t('deactivate')}
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
      <ConfirmDialog
        open={confirming}
        onOpenChange={setConfirming}
        title={t('deactivateTitle', { period: row.periodKey })}
        confirmLabel={t('deactivate')}
        busyLabel={t('deactivating')}
        hold
        onConfirm={confirm}
      />
    </>
  )
}

interface CeaValues {
  periodKey: string
  factor: string
  fromMonth: string
  fromYear: string
  toMonth: string
  toYear: string
  notes: string
}

function valuesFor(row: CeaRow | 'new' | null): CeaValues {
  const source = row && row !== 'new' ? row : ceaDefaults(new Date())
  return {
    periodKey: row && row !== 'new' ? row.periodKey : '',
    factor: row && row !== 'new' ? row.factor : '',
    fromMonth: String(source.fromMonth),
    fromYear: String(source.fromYear),
    toMonth: source.toMonth === null ? '' : String(source.toMonth),
    toYear: source.toYear === null ? '' : String(source.toYear),
    notes: row && row !== 'new' ? row.notes : '',
  }
}

const YEAR = /^\d{4}$/

function CeaSheet({ row, onClose }: { row: CeaRow | 'new' | null; onClose: () => void }) {
  const t = useTranslations('factors.cea')
  const te = useTranslations('factors.edit')
  const tc = useTranslations('app.common')
  const longMonth = useMonthName('long')
  const refresh = useRefreshFactors()
  const create = useFactorsCeaCreate()
  const update = useFactorsCeaUpdate()
  const schema = z
    .object({
      periodKey: z.string().trim().min(1, t('required')),
      factor: z
        .string()
        .trim()
        .min(1, t('required'))
        .refine((v) => isDecimalText(v), te('invalidNumber')),
      fromMonth: z.string(),
      fromYear: z.string().trim().regex(YEAR, t('invalidYear')),
      toMonth: z.string(),
      toYear: z
        .string()
        .trim()
        .refine((v) => v === '' || YEAR.test(v), t('invalidYear')),
      notes: z.string(),
    })
    .refine((v) => (v.toMonth === '') === (v.toYear.trim() === ''), {
      error: t('endBoth'),
      path: ['toYear'],
    })
  const form = useForm<CeaValues>({ resolver: zodResolver(schema), values: valuesFor(row) })
  const { errors, isSubmitting } = form.formState
  const monthOptions = MONTHS.map((m) => ({ value: String(m), label: longMonth(m) }))

  const submit = form.handleSubmit(async (values) => {
    const payload = {
      periodKey: values.periodKey.trim(),
      factor: values.factor.trim(),
      fromMonth: Number(values.fromMonth),
      fromYear: Number(values.fromYear),
      toMonth: values.toMonth ? Number(values.toMonth) : null,
      toYear: values.toYear.trim() ? Number(values.toYear) : null,
      notes: values.notes.trim(),
    }
    try {
      if (row && row !== 'new') {
        await update.mutateAsync({ data: { id: row.id, ...payload } })
        toast.success(t('updated'))
      } else {
        await create.mutateAsync({ data: payload })
        toast.success(t('added'))
      }
      await refresh()
      onClose()
    } catch (error) {
      toast.error(errorMessage(error, tc('somethingWrong')))
    }
  })

  return (
    <Sheet open={row !== null} onOpenChange={(open) => !open && onClose()}>
      <SheetContent className="w-full gap-0 overflow-y-auto sm:max-w-md">
        <SheetHeader className="border-b">
          <SheetTitle>{row === 'new' ? t('addTitle') : t('editTitle')}</SheetTitle>
        </SheetHeader>
        <form id="cea-form" className="grid gap-4 p-4" onSubmit={(e) => void submit(e)} noValidate>
          <Field data-invalid={!!errors.periodKey}>
            <FieldLabel htmlFor="cea-period">{t('periodKey')}</FieldLabel>
            <Input
              id="cea-period"
              placeholder={t('periodPlaceholder')}
              autoComplete="off"
              aria-invalid={!!errors.periodKey}
              {...form.register('periodKey')}
            />
            <FieldError errors={[errors.periodKey]} />
          </Field>
          <Field data-invalid={!!errors.factor}>
            <FieldLabel htmlFor="cea-factor">{t('factor')}</FieldLabel>
            <Input
              id="cea-factor"
              type="number"
              step="0.000001"
              min="0"
              inputMode="decimal"
              placeholder="0.727"
              aria-invalid={!!errors.factor}
              className="tabular-nums"
              {...form.register('factor')}
            />
            <FieldError errors={[errors.factor]} />
          </Field>
          <MonthYear
            legend={t('validFrom')}
            idPrefix="cea-from"
            monthField="fromMonth"
            yearField="fromYear"
            control={form.control}
            register={form.register}
            monthOptions={monthOptions}
            error={errors.fromYear?.message}
          />
          <MonthYear
            legend={t('validTo')}
            idPrefix="cea-to"
            monthField="toMonth"
            yearField="toYear"
            control={form.control}
            register={form.register}
            monthOptions={[{ value: '', label: t('noMonth') }, ...monthOptions]}
            error={errors.toYear?.message}
          />
          <Field>
            <FieldLabel htmlFor="cea-notes">{t('notes')}</FieldLabel>
            <Textarea id="cea-notes" rows={3} {...form.register('notes')} />
          </Field>
        </form>
        <SheetFooter className="flex-row justify-end border-t">
          <Button variant="outline" onClick={onClose}>
            {tc('cancel')}
          </Button>
          <Button type="submit" form="cea-form" pending={isSubmitting}>
            {isSubmitting ? tc('saving') : tc('save')}
          </Button>
        </SheetFooter>
      </SheetContent>
    </Sheet>
  )
}

function MonthYear({
  legend,
  idPrefix,
  monthField,
  yearField,
  control,
  register,
  monthOptions,
  error,
}: {
  legend: string
  idPrefix: string
  monthField: 'fromMonth' | 'toMonth'
  yearField: 'fromYear' | 'toYear'
  control: ReturnType<typeof useForm<CeaValues>>['control']
  register: ReturnType<typeof useForm<CeaValues>>['register']
  monthOptions: { value: string; label: string }[]
  error: string | undefined
}) {
  const t = useTranslations('factors.cea')
  const tf = useTranslations('factors')
  return (
    <Field data-invalid={!!error}>
      <FieldLabel htmlFor={`${idPrefix}-month`}>{legend}</FieldLabel>
      <div className="grid grid-cols-[1fr_7rem] gap-2">
        <Controller
          control={control}
          name={monthField}
          render={({ field }) => (
            <SimpleSelect
              id={`${idPrefix}-month`}
              aria-label={`${legend}: ${t('month')}`}
              value={field.value}
              onChange={field.onChange}
              options={monthOptions}
            />
          )}
        />
        <Input
          aria-label={`${legend}: ${tf('year')}`}
          inputMode="numeric"
          maxLength={4}
          aria-invalid={!!error}
          className="tabular-nums"
          {...register(yearField)}
        />
      </div>
      <FieldError>{error}</FieldError>
    </Field>
  )
}

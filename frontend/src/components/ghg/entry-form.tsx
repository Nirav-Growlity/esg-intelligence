import { zodResolver } from '@hookform/resolvers/zod'
import { useQuery } from '@tanstack/react-query'
import { RotateCcw } from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { type Control, useForm, useWatch } from 'react-hook-form'
import { toast } from 'sonner'
import { useFormatter, useTranslations } from 'use-intl'
import { z } from 'zod'

import { ApiError } from '@/api/fetcher'
import { ghgCreateEntry, ghgUpdateEntry } from '@/api/generated/ghg/ghg'
import type { EntryRow } from '@/api/generated/model'
import { AirportCombobox } from '@/components/ghg/airport-combobox'
import { type CurrentFile, FileField, type UploadTarget } from '@/components/ghg/file-field'
import { useGoToEntry } from '@/lib/ghg/use-go-to-entry'
import { FlightRoute } from '@/components/ghg/flight-route'
import { NumberInput } from '@/components/ghg/number-input'
import { SearchSelect } from '@/components/search-select'
import { SimpleSelect } from '@/components/simple-select'
import { Button } from '@/components/ui/button'
import { Field, FieldError, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { errorMessage } from '@/lib/errors'
import { pulse } from '@/lib/motion'
import { loadAirports, roundedDistance } from '@/lib/ghg/airports'
import { useRefreshEntries, useReportNumber } from '@/lib/ghg/api'
import {
  asText,
  autoSelections,
  editingHistoricalEntry,
  type EngineContext,
  fieldOptions,
  type FormConfig,
  type FormField,
  hasAirportFields,
  isVisible,
  resetsFor,
  showsRequired,
  validate,
  type Values,
} from '@/lib/ghg/form-engine'
import { valuesAfterSave } from '@/lib/ghg/protocol'
import type { Step } from '@/lib/ghg/questions'
import { isIata, useAirportTravel } from '@/lib/ghg/use-airport-travel'
import { nextMonth } from '@/lib/period'
import { useDebounced } from '@/lib/use-debounced'
import { cn } from '@/lib/utils'

// Fields the form draws; the rest render nothing today.
const DRAWN = new Set(['select', 'number', 'text', 'url', 'airport_autocomplete', 'file'])
const isRouteWidget = (field: FormField) =>
  field.type === 'widget' && field.widget?.type === 'airport_selector'
// Long lists are typed to filter, as today's searchable selects are.
const SEARCH_FROM = 8

/** Today's form engine on react-hook-form: the question's fields in order, shown, filled and
 * cleared by the form's own rules; the server checks everything again. A category's form opens
 * with its methodology chosen and its methodology field hidden (formClient.tsx:252-272). */
export function EntryForm({
  config,
  step,
  siteId,
  month,
  year,
  editing,
  proposal,
  onDone,
}: {
  config: FormConfig
  step: Step
  siteId: string
  month: number
  year: number
  editing: EntryRow | null
  /** An entry read from a bill, not saved yet: its answers so far and where they go. It keeps
   * the bill as its Supporting Document, so the form asks for none. */
  proposal?: { values: Values; save: (payload: Values) => Promise<void> }
  onDone: () => void
}) {
  const t = useTranslations('ghg.form')
  const tc = useTranslations('app.common')
  const intl = useFormatter()
  const goTo = useGoToEntry()
  const refresh = useRefreshEntries()
  const { code, methodology } = step
  const start = proposal?.values
  const fresh: Values = useMemo(
    () => start ?? (methodology ? { methodology } : {}),
    [start, methodology],
  )
  const fileId = config.fields.find((f) => f.type === 'file')?.id
  // The file field holds the stored key while the entry keeps its file; a key sent back keeps it.
  // ADR 0024 (5): today's form sent the field empty and the edit dropped the file.
  const context: EngineContext = useMemo(
    () => ({
      defaultValues:
        editing?.fileKey && fileId
          ? { ...editing.info, [fileId]: editing.fileKey }
          : (editing?.info ?? fresh),
    }),
    [editing, fresh, fileId],
  )
  const current: CurrentFile | null = useMemo(
    () =>
      editing?.fileKey
        ? { entryId: editing.id, key: editing.fileKey, name: editing.fileName ?? '' }
        : null,
    [editing],
  )
  const uploadTarget: UploadTarget = {
    siteId,
    questionCode: code,
    month: editing?.month ?? month,
    year: editing?.year ?? year,
  }
  const [uploading, setUploading] = useState(false)
  const saveButton = useRef<HTMLButtonElement>(null)
  const schema = useMemo(
    () =>
      z.record(z.string(), z.unknown()).superRefine((values, ctx) => {
        for (const [path, message] of Object.entries(validate(config, values, year, { context }))) {
          ctx.addIssue({ code: 'custom', path: [path], message })
        }
      }),
    [config, year, context],
  )
  const form = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: context.defaultValues,
  })
  const values = useWatch({ control: form.control }) as Values
  const { errors, isSubmitting } = form.formState

  // A visible select with one option takes it (FormEngine.tsx:342).
  useEffect(() => {
    for (const [id, value] of Object.entries(autoSelections(config, values, year, context))) {
      form.setValue(id, value)
    }
  }, [config, values, year, context, form])

  const airports = hasAirportFields(config)
  // An entry saved without airports gets the route calculator instead of the airport fields.
  const routeWidget = airports && editingHistoricalEntry(context)
  useEffect(() => {
    if (airports) void loadAirports()
  }, [airports])
  useAirportTravel(form, config, year, context)

  // FormEngine.tsx:443-479: the route calculator sets both airports, then `travel` from them,
  // or clears it while either is missing.
  const pickRoute = async (origin: string | null, destination: string | null) => {
    form.setValue('origin_airport', origin, { shouldValidate: true, shouldDirty: true })
    form.setValue('destination_airport', destination, { shouldValidate: true, shouldDirty: true })
    if (isIata(origin) && isIata(destination)) {
      const km = await roundedDistance(origin, destination)
      if (km !== null) form.setValue('travel', String(km), { shouldDirty: true })
    } else {
      form.setValue('travel', '', { shouldDirty: true })
    }
  }

  const change = (id: string, value: unknown) => {
    form.setValue(id, value, { shouldValidate: form.formState.isSubmitted })
    for (const [target, cleared] of Object.entries(resetsFor(config, id))) {
      form.setValue(target, cleared)
    }
  }

  const save = async (payload: Values): Promise<boolean> => {
    try {
      if (proposal) {
        await proposal.save(payload)
        onDone()
        return true
      }
      if (editing) {
        await ghgUpdateEntry(
          { entryId: editing.id, questionCode: code, year, formPayload: payload },
          { dryRun: false },
        )
      } else {
        await ghgCreateEntry(
          { siteId, month, year, questionCode: code, formPayload: payload },
          { dryRun: false },
        )
      }
      toast.success(t('saved'))
      pulse(saveButton.current)
      form.reset(valuesAfterSave(code, fresh, payload))
      onDone()
      await refresh()
      return true
    } catch (error) {
      if (error instanceof ApiError) {
        for (const [field, message] of Object.entries(error.fieldErrors)) {
          const id = field.replace(/^formPayload\./, '')
          if (id !== field) form.setError(id, { message })
        }
        if (error.problem.detail === 'Entry not found') onDone()
      }
      toast.error(errorMessage(error, tc('somethingWrong')))
      return false
    }
  }

  const next = nextMonth(month, year)
  const toNextMonth = () => {
    if (next.future) {
      toast.error(t('future'))
      return
    }
    void goTo(siteId, step, { month: String(next.month), year: String(next.year) })
  }

  const saveAndContinue = async () => {
    const filled = Object.entries(form.getValues()).some(
      ([key, value]) =>
        key !== 'remark' &&
        key !== 'remarks' &&
        value !== null &&
        value !== undefined &&
        value !== '',
    )
    if (!filled) {
      onDone()
      toNextMonth()
      return
    }
    await form.handleSubmit(async (payload) => {
      if (await save(payload)) toNextMonth()
    })()
  }

  const fields = config.fields.filter(
    (f) =>
      (DRAWN.has(f.type) || isRouteWidget(f)) &&
      !(proposal && f.type === 'file') &&
      !(routeWidget && f.type === 'airport_autocomplete') &&
      !(methodology && f.id === 'methodology') &&
      isVisible(config, f, values, year, context),
  )

  return (
    <form
      noValidate
      onSubmit={(event) => void form.handleSubmit(save)(event)}
      className="grid grid-cols-[minmax(0,1fr)] gap-5"
    >
      <div className="grid grid-cols-[minmax(0,1fr)] gap-x-4 gap-y-4 sm:grid-cols-2 xl:grid-cols-3">
        {fields.map((field) =>
          isRouteWidget(field) ? (
            <FlightRoute
              key={field.id}
              label={field.label || field.id}
              onRoute={(origin, destination) => void pickRoute(origin, destination)}
            />
          ) : (
            <EntryField
              key={field.id}
              field={field}
              control={form.control}
              options={field.type === 'select' ? fieldOptions(config, field, values, year) : []}
              error={errors[field.id]?.message}
              disabled={Boolean(field.disabled) || (editing !== null && field.type === 'select')}
              onChange={(value) => change(field.id, value)}
              file={{
                current,
                target: uploadTarget,
                onBusy: setUploading,
                onProblem: (message) =>
                  message ? form.setError(field.id, { message }) : form.clearErrors(field.id),
              }}
            />
          ),
        )}
      </div>
      <div className="flex flex-wrap items-center justify-end gap-2 border-t pt-4">
        <Button
          type="button"
          variant="ghost"
          className="mr-auto"
          onClick={() => {
            form.reset(fresh)
            if (!proposal) onDone()
          }}
        >
          <RotateCcw data-icon="inline-start" />
          {t('reset')}
        </Button>
        <EmissionPreview
          config={config}
          values={values}
          context={context}
          code={code}
          siteId={siteId}
          month={month}
          year={year}
          entryId={editing?.id ?? null}
        />
        {!proposal && (
          <Button
            type="button"
            variant="outline"
            disabled={isSubmitting || uploading}
            onClick={() => void saveAndContinue()}
          >
            {t('saveContinue', {
              month: intl.dateTime(new Date(Date.UTC(next.year, next.month - 1, 1)), {
                month: 'short',
                year: 'numeric',
                timeZone: 'UTC',
              }),
            })}
          </Button>
        )}
        <Button ref={saveButton} type="submit" disabled={uploading} pending={isSubmitting}>
          {t('save')}
        </Button>
      </div>
    </form>
  )
}

function EntryField({
  field,
  control,
  options,
  error,
  disabled,
  onChange,
  file,
}: {
  field: FormField
  control: Control<Values>
  options: { value: string; label: string; group?: string }[]
  error: string | undefined
  disabled: boolean
  onChange: (value: unknown) => void
  file: {
    current: CurrentFile | null
    target: UploadTarget
    onBusy: (busy: boolean) => void
    onProblem: (message: string | null) => void
  }
}) {
  const t = useTranslations('ghg.form')
  const value: unknown = useWatch({ control, name: field.id })
  const id = `entry-${field.id}`
  const label = field.label || field.id
  const text = value === null || value === undefined ? '' : asText(value)
  const choices = options.map((o) => ({
    value: o.value,
    label: o.group ? `${o.group} - ${o.label}` : o.label,
  }))

  let control_
  if (field.type === 'select') {
    const props = {
      id,
      value: text,
      options: choices,
      placeholder: t('select', { label }),
      disabled,
      invalid: Boolean(error),
      onChange: (next: string) => onChange(next || null),
    }
    control_ =
      choices.length > SEARCH_FROM ? (
        <SearchSelect {...props} emptyText={t('noOptions')} />
      ) : (
        <SimpleSelect {...props} />
      )
  } else if (field.type === 'number') {
    control_ = (
      <NumberInput
        id={id}
        value={value}
        disabled={disabled}
        invalid={Boolean(error)}
        placeholder={field.placeholder ?? undefined}
        onChange={onChange}
      />
    )
  } else if (field.type === 'file') {
    control_ = (
      <FileField
        id={id}
        field={field}
        value={value}
        current={file.current}
        target={file.target}
        invalid={Boolean(error)}
        onChange={onChange}
        onBusy={file.onBusy}
        onProblem={file.onProblem}
      />
    )
  } else if (field.type === 'airport_autocomplete') {
    control_ = (
      <AirportCombobox
        id={id}
        value={text}
        disabled={disabled}
        invalid={Boolean(error)}
        placeholder={field.placeholder ?? undefined}
        onChange={onChange}
      />
    )
  } else {
    control_ = (
      <Input
        id={id}
        type={field.type === 'url' ? 'url' : 'text'}
        value={text}
        disabled={disabled}
        aria-invalid={Boolean(error) || undefined}
        placeholder={field.placeholder ?? undefined}
        onChange={(event) => onChange(event.target.value)}
      />
    )
  }

  return (
    <Field data-invalid={Boolean(error)} className={cn(field.type === 'file' && 'col-span-full')}>
      <FieldLabel htmlFor={id}>
        {label}
        {showsRequired(field) && (
          <span aria-hidden className="text-destructive">
            *
          </span>
        )}
      </FieldLabel>
      {control_}
      <FieldError errors={[error ? { message: error } : undefined]} />
    </Field>
  )
}

/** The emission this entry would save, from a dry run of the create or update operation; it
 * never writes. Shown once the form's own rules pass. */
function EmissionPreview({
  config,
  values,
  context,
  code,
  siteId,
  month,
  year,
  entryId,
}: {
  config: FormConfig
  values: Values
  context: EngineContext
  code: string
  siteId: string
  month: number
  year: number
  entryId: string | null
}) {
  const t = useTranslations('ghg')
  const number = useReportNumber()
  const settled = useDebounced(values, 500)
  const ready = Object.keys(validate(config, settled, year, { context })).length === 0
  const preview = useQuery({
    queryKey: ['ghg-preview', siteId, code, month, year, entryId, settled],
    queryFn: async ({ signal }) => {
      const out = entryId
        ? await ghgUpdateEntry(
            { entryId, questionCode: code, year, formPayload: settled },
            { dryRun: true },
            { signal },
          )
        : await ghgCreateEntry(
            { siteId, month, year, questionCode: code, formPayload: settled },
            { dryRun: true },
            { signal },
          )
      return out.result.entries[0]?.emission ?? null
    },
    enabled: ready,
    retry: false,
    staleTime: Infinity,
  })
  if (!ready || preview.isError) return null
  return (
    <output
      aria-live="polite"
      className="mr-2 flex items-baseline gap-1.5 text-sm text-muted-foreground"
    >
      <span>{t('form.preview')}</span>
      <span className="text-base font-medium text-foreground tabular-nums">
        {preview.isPending ? '…' : number(preview.data)}
      </span>
      <span>{t('footer.unit')}</span>
    </output>
  )
}

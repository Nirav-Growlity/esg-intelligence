import { useQueryClient } from '@tanstack/react-query'
import { Pencil } from 'lucide-react'
import { type BaseSyntheticEvent, type ReactNode, useCallback, useState } from 'react'
import { flushSync } from 'react-dom'
import { useForm, useWatch } from 'react-hook-form'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { getAccountsSessionQueryKey } from '@/api/generated/accounts/accounts'
import type { OrgDetail } from '@/api/generated/model'
import {
  getOrgsDetailQueryKey,
  useOrgsChangeMeasurementYear,
  useOrgsDetail,
  useOrgsReplaceLogo,
  useOrgsUpdate,
} from '@/api/generated/orgs/orgs'
import { BusinessFields } from '@/components/business-fields'
import { CountryStateFields } from '@/components/geo-fields'
import { LogoField } from '@/components/logo-field'
import { Button } from '@/components/ui/button'
import { Field, FieldError, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { Textarea } from '@/components/ui/textarea'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { employeeLabel } from '@/lib/employees'
import { errorMessage, focusField, showFieldErrors } from '@/lib/errors'
import { useFormatDate } from '@/lib/format'
import { useCountryName, useStateOptions } from '@/lib/geo'
import { onEscape } from '@/lib/keys'
import { NO_LOGO_CHANGE } from '@/lib/logo'
import { useSession } from '@/lib/session'
import { cn } from '@/lib/utils'

const GROUPS = {
  company: ['companyName', 'website', 'about'],
  address: ['address', 'country', 'state', 'city', 'zipCode'],
  business: ['sector', 'subSector', 'industry', 'employee'],
} as const
type Group = keyof typeof GROUPS
const GROUP_NAMES = Object.keys(GROUPS) as Group[]
const PROFILE_FIELDS = Object.values(GROUPS).flat()
type ProfileField = (typeof PROFILE_FIELDS)[number]
type ProfileValues = Record<ProfileField, string>
const WIDE = new Set<ProfileField>(['about', 'address'])

function useRefreshOrg(orgId: string) {
  const queryClient = useQueryClient()
  return async () => {
    await queryClient.invalidateQueries({ queryKey: getOrgsDetailQueryKey(orgId) })
    await queryClient.invalidateQueries({ queryKey: getAccountsSessionQueryKey() })
  }
}

/** The organization as plain facts; one group at a time turns into fields (ADR 0035). */
export function OrganizationSettings() {
  const t = useTranslations('app.common')
  const orgId = useSession().org?.id ?? ''
  const detail = useOrgsDetail(orgId, { query: { enabled: !!orgId } })
  if (detail.data) {
    return (
      <div className="grid animate-reveal grid-cols-1 gap-4">
        <Identity org={detail.data} />
        <Details org={detail.data} />
      </div>
    )
  }
  if (detail.isError) return <p className="text-destructive">{t('loadFailed')}</p>
  return (
    <div className="grid gap-4" aria-hidden>
      <Skeleton className="h-46 w-full rounded-xl" />
      <Skeleton className="h-40 w-full rounded-xl" />
      <Skeleton className="h-40 w-full rounded-xl" />
      <Skeleton className="h-32 w-full rounded-xl" />
    </div>
  )
}

/** Logo, name and the facts nobody edits here, with the measurement year among them. */
function Identity({ org }: { org: OrgDetail }) {
  const t = useTranslations('app')
  const formatDate = useFormatDate()
  return (
    <section className="rounded-xl border bg-card">
      <div className="flex flex-wrap items-start gap-x-8 gap-y-4 p-5">
        {(org.canReplaceLogo || org.logoUrl) && <Logo org={org} />}
        <div className="grid min-w-44 flex-1 gap-0.5 self-center">
          <h3 className="text-base font-medium text-pretty">{org.companyName}</h3>
          <span className="break-all text-muted-foreground">{org.website}</span>
        </div>
      </div>
      <dl className="grid divide-y border-t">
        <Fact label={t('orgFields.orgCode')}>{org.orgCode}</Fact>
        <Fact label={t('orgFields.expiryDate')}>{formatDate(org.expiryDate)}</Fact>
        <MeasurementYear org={org} />
      </dl>
    </section>
  )
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex min-h-12 flex-wrap items-center justify-between gap-x-4 gap-y-2 px-5 py-2">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="tabular-nums">{children}</dd>
    </div>
  )
}

/** The logo saves on its own, through its own route (UpdateOrganization.tsx:237-247). */
function Logo({ org }: { org: OrgDetail }) {
  const t = useTranslations('app')
  const replaceLogo = useOrgsReplaceLogo()
  const refresh = useRefreshOrg(org.id)
  const [logo, setLogo] = useState(NO_LOGO_CHANGE)
  const [checking, setChecking] = useState(false)
  const onChecking = useCallback((on: boolean) => setChecking(on), [])

  if (!org.canReplaceLogo) {
    return (
      <img
        src={org.logoUrl ?? ''}
        alt={t('logo.label')}
        className="max-h-16 max-w-44 object-contain"
      />
    )
  }
  const save = async () => {
    if (!logo.file) return
    try {
      await replaceLogo.mutateAsync({ data: { file: logo.file } })
      toast.success(t('logo.saved'))
      await refresh()
      setLogo(NO_LOGO_CHANGE)
    } catch (error) {
      toast.error(errorMessage(error, t('common.somethingWrong')))
    }
  }
  return (
    <div className="flex flex-wrap items-end gap-2">
      <LogoField
        id="org-logo"
        label={t('logo.label')}
        currentUrl={org.logoUrl ?? null}
        value={logo}
        onChange={setLogo}
        onChecking={onChecking}
        disabled={replaceLogo.isPending}
      />
      {logo.file && (
        <Button disabled={checking} pending={replaceLogo.isPending} onClick={() => void save()}>
          {replaceLogo.isPending ? t('common.saving') : t('common.save')}
        </Button>
      )}
    </div>
  )
}

const MEASUREMENT_YEARS = [
  ['Calendar Year', 'calendarYear'],
  ['Financial Year', 'financialYear'],
] as const

/** Its own operation, for the org admin alone; the server says whether anything changed. */
function MeasurementYear({ org }: { org: OrgDetail }) {
  const t = useTranslations('app')
  const canEdit = useSession().user.role === 'org_admin'
  const change = useOrgsChangeMeasurementYear()
  const refresh = useRefreshOrg(org.id)
  const [picked, setPicked] = useState<string | null>(null)
  const value = picked ?? org.measurementYear

  const save = async () => {
    try {
      const { result } = await change.mutateAsync({ data: { measurementYear: value } })
      toast.success(
        result.changed
          ? t('orgSettings.measurementUpdated')
          : t('orgSettings.measurementUnchanged'),
      )
      await refresh()
      setPicked(null)
    } catch (error) {
      toast.error(errorMessage(error, t('common.somethingWrong')))
    }
  }

  return (
    <Fact label={t('orgSettings.measurementYear')}>
      {canEdit ? (
        <div className="flex flex-wrap items-center gap-2">
          {picked !== null && picked !== org.measurementYear && (
            <Button pending={change.isPending} onClick={() => void save()}>
              {change.isPending ? t('common.saving') : t('common.save')}
            </Button>
          )}
          <ToggleGroup
            aria-label={t('orgSettings.measurementYear')}
            spacing={0}
            value={[value]}
            onValueChange={(next) => {
              if (typeof next[0] === 'string') setPicked(next[0])
            }}
            disabled={change.isPending}
          >
            {MEASUREMENT_YEARS.map(([stored, key]) => (
              <ToggleGroupItem key={stored} value={stored} className="px-3">
                {t(`orgSettings.${key}`)}
              </ToggleGroupItem>
            ))}
          </ToggleGroup>
        </div>
      ) : (
        (() => {
          const key = MEASUREMENT_YEARS.find(([stored]) => stored === org.measurementYear)?.[1]
          return key ? t(`orgSettings.${key}`) : org.measurementYear
        })()
      )}
    </Fact>
  )
}

function Details({ org }: { org: OrgDetail }) {
  const t = useTranslations('app')
  const update = useOrgsUpdate()
  const refresh = useRefreshOrg(org.id)
  const [open, setOpen] = useState<Group[]>([])
  const form = useForm<ProfileValues>({
    values: {
      ...(Object.fromEntries(PROFILE_FIELDS.map((f) => [f, org[f]])) as ProfileValues),
      sector: org.classification.sector,
      subSector: org.classification.subSector,
    },
  })
  const { errors, isSubmitting, isDirty } = form.formState

  const cancel = () => {
    // A save on its way can still be refused, and then needs what was typed.
    if (isSubmitting) return
    form.reset()
    setOpen([])
  }

  const submit = (event: BaseSyntheticEvent) =>
    form.handleSubmit(async (values) => {
      try {
        // Every field goes with each save, as today; the ones no group shows stay as they are.
        const payload = {
          ...values,
          id: org.id,
          measurementYear: org.measurementYear,
          scope3Selection: org.scope3Selection,
          expiryDate: org.expiryDate,
        }
        await update.mutateAsync({ data: { payload: JSON.stringify(payload) } })
        await refresh()
        toast.success(t('orgSettings.updated'))
        setOpen([])
      } catch (error) {
        if (showFieldErrors(error, form.setError, PROFILE_FIELDS)) {
          const refused = PROFILE_FIELDS.filter((field) => form.getFieldState(field).error)
          // A refused field may sit in a group that is still text, so its group opens too, at
          // once, so the first one can take the focus.
          flushSync(() =>
            setOpen((current) =>
              GROUP_NAMES.filter(
                (name) =>
                  current.includes(name) || GROUPS[name].some((field) => refused.includes(field)),
              ),
            ),
          )
          focusField('org', refused[0])
          toast.error(t('orgSettings.fieldsRequired'))
        } else {
          toast.error(errorMessage(error, t('common.somethingWrong')))
        }
      }
    })(event)

  const titles: Record<Group, string> = {
    company: t('orgSettings.company'),
    address: t('orgFields.address'),
    business: t('orgSettings.business'),
  }

  return (
    <form
      className="grid grid-cols-1 gap-4"
      onSubmit={(e) => void submit(e)}
      onKeyDown={open.length ? onEscape(cancel) : undefined}
      noValidate
    >
      {GROUP_NAMES.map((name) => {
        const editing = open.includes(name)
        return (
          <section key={name} className="rounded-xl border bg-card p-5" aria-label={titles[name]}>
            <div className="mb-4 flex min-h-8 items-center justify-between gap-3">
              <h3 className="font-medium">{titles[name]}</h3>
              {editing ? (
                <div className="flex gap-2">
                  <Button variant="outline" disabled={isSubmitting} onClick={cancel}>
                    {t('common.cancel')}
                  </Button>
                  <Button type="submit" disabled={!isDirty} pending={isSubmitting}>
                    {isSubmitting ? t('common.saving') : t('common.save')}
                  </Button>
                </div>
              ) : (
                org.canEdit && (
                  <Button
                    variant="outline"
                    aria-label={`${t('common.edit')}: ${titles[name]}`}
                    // Leaving a changed group would drop its changes, so it is saved or
                    // cancelled first.
                    disabled={isDirty}
                    onClick={() => {
                      form.reset()
                      setOpen([name])
                    }}
                  >
                    <Pencil data-icon="inline-start" />
                    {t('common.edit')}
                  </Button>
                )
              )}
            </div>
            {editing ? (
              <GroupFields
                group={name}
                form={form}
                errors={errors}
                locked={org.classification.locked}
              />
            ) : (
              <GroupFacts group={name} org={org} />
            )}
          </section>
        )
      })}
    </form>
  )
}

function GroupFacts({ group, org }: { group: Group; org: OrgDetail }) {
  const t = useTranslations('app.orgFields')
  const countryName = useCountryName()
  const states = useStateOptions(org.country)
  const shown = (field: ProfileField) => {
    if (field === 'country') return org.country && countryName(org.country)
    if (field === 'state') return states.find((s) => s.value === org.state)?.label ?? org.state
    if (field === 'sector' || field === 'subSector' || field === 'industry') {
      return org.classification[field]
    }
    if (field === 'employee') return employeeLabel(org.employee)
    return org[field]
  }
  return (
    <dl className="grid gap-x-6 gap-y-4 sm:grid-cols-2 lg:grid-cols-3">
      {GROUPS[group].map((field) => (
        <div key={field} className={cn('grid gap-0.5', WIDE.has(field) && 'col-span-full')}>
          <dt className="text-xs text-muted-foreground">{t(field)}</dt>
          <dd className="break-words whitespace-pre-line">{shown(field) || '—'}</dd>
        </div>
      ))}
    </dl>
  )
}

function GroupFields({
  group,
  form,
  errors,
  locked,
}: {
  group: Group
  form: ReturnType<typeof useForm<ProfileValues>>
  errors: ReturnType<typeof useForm<ProfileValues>>['formState']['errors']
  locked: boolean
}) {
  const t = useTranslations('app.orgFields')
  const values = useWatch({ control: form.control }) as ProfileValues
  const { country, state } = values
  const change = (field: ProfileField, value: string) => {
    form.setValue(field, value, { shouldDirty: true })
    // The server's refusal was about the value just replaced.
    form.clearErrors(field)
  }
  if (group === 'business') {
    return (
      <div className="grid animate-reveal grid-cols-1 gap-4 sm:grid-cols-2">
        <BusinessFields
          idPrefix="org"
          values={values}
          onChange={change}
          errors={errors}
          locked={locked}
        />
      </div>
    )
  }
  return (
    <div className="grid animate-reveal grid-cols-1 gap-4 sm:grid-cols-2">
      {GROUPS[group].map((name) => {
        if (name === 'state') return null
        if (name === 'country') {
          return (
            <CountryStateFields
              key={name}
              idPrefix="org"
              labels={{ country: t('country'), state: t('state') }}
              country={country}
              state={state}
              onChange={change}
              errors={errors}
            />
          )
        }
        const invalid = !!errors[name]
        return (
          <Field
            key={name}
            data-invalid={invalid}
            className={cn(WIDE.has(name) && 'col-span-full')}
          >
            <FieldLabel htmlFor={`org-${name}`}>{t(name)}</FieldLabel>
            {name === 'about' ? (
              <Textarea id={`org-${name}`} rows={3} {...form.register(name)} />
            ) : (
              <Input id={`org-${name}`} aria-invalid={invalid} {...form.register(name)} />
            )}
            <FieldError errors={[errors[name]]} />
          </Field>
        )
      })}
    </div>
  )
}

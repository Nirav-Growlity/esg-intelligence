import { Link, useNavigate } from '@tanstack/react-router'
import { type BaseSyntheticEvent, useCallback, useRef, useState } from 'react'
import { Controller, useForm, useWatch } from 'react-hook-form'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { ApiError } from '@/api/fetcher'
import type { OrgDetail } from '@/api/generated/model'
import { useOrgsCreate, useOrgsFeatureMatrix, useOrgsUpdate } from '@/api/generated/orgs/orgs'
import { FeatureMatrix } from '@/components/feature-matrix'
import { BusinessFields } from '@/components/business-fields'
import { CountryStateFields } from '@/components/geo-fields'
import { LogoField } from '@/components/logo-field'
import { SimpleSelect } from '@/components/simple-select'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Field, FieldError, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { Switch } from '@/components/ui/switch'
import { Textarea } from '@/components/ui/textarea'
import { savedText, useRefreshApprovals } from '@/lib/approvals/held'
import { useRefreshUsers } from '@/lib/users'
import { errorMessage, focusField, showFieldErrors } from '@/lib/errors'
import { NO_LOGO_CHANGE } from '@/lib/logo'
import { mailFailed } from '@/lib/mail'
import { pulse } from '@/lib/motion'

const PLANS = ['basic', 'pro', 'premium', 'enterprise', 'custom'] as const
const SCOPE3 = ['both', 'defra', 'ghg_protocol'] as const
const MEASUREMENT_YEARS = ['Calendar Year', 'Financial Year'] as const

interface Values {
  orgCode: string
  companyName: string
  address: string
  country: string
  state: string
  city: string
  zipCode: string
  website: string
  sector: string
  subSector: string
  industry: string
  employee: string
  about: string
  subscription: string
  expiryDate: string
  siteLimit: string
  userLimit: string
  measurementYear: string
  scope3Selection: string
  makerCheckerEnabled: boolean
  adminName: string
  adminEmail: string
  adminMobile: string
  adminDesignation: string
}

const FIELDS: (keyof Values)[] = [
  'orgCode',
  'companyName',
  'address',
  'country',
  'state',
  'city',
  'zipCode',
  'website',
  'sector',
  'subSector',
  'industry',
  'employee',
  'about',
  'subscription',
  'expiryDate',
  'siteLimit',
  'userLimit',
  'measurementYear',
  'scope3Selection',
  'makerCheckerEnabled',
  'adminName',
  'adminEmail',
  'adminMobile',
  'adminDesignation',
]

function initialValues(org?: OrgDetail): Values {
  return {
    orgCode: org?.orgCode ?? '',
    companyName: org?.companyName ?? '',
    address: org?.address ?? '',
    country: org?.country ?? '',
    state: org?.state ?? '',
    city: org?.city ?? '',
    zipCode: org?.zipCode ?? '',
    website: org?.website ?? '',
    sector: org?.classification.sector ?? '',
    subSector: org?.classification.subSector ?? '',
    industry: org?.industry ?? '',
    employee: org?.employee ?? '',
    about: org?.about ?? '',
    subscription: org?.subscription ?? '',
    expiryDate: org?.expiryDate.slice(0, 10) ?? '',
    siteLimit: org?.siteLimit?.toString() ?? '',
    userLimit: org?.userLimit?.toString() ?? '',
    measurementYear: org?.measurementYear ?? MEASUREMENT_YEARS[0],
    scope3Selection: org?.scope3Selection || 'both',
    makerCheckerEnabled: org?.makerCheckerEnabled ?? false,
    adminName: '',
    adminEmail: '',
    adminMobile: '',
    adminDesignation: '',
  }
}

const limit = (value: string) => (value.trim() === '' ? null : Number(value))

/** Staff create and edit of an organization. Edit leaves the org admin as it is. */
export function OrgForm({ org }: { org?: OrgDetail }) {
  const t = useTranslations('app')
  const ta = useTranslations('admin.organizations')
  const navigate = useNavigate()
  const refresh = useRefreshUsers()
  const refreshApprovals = useRefreshApprovals()
  const create = useOrgsCreate()
  const update = useOrgsUpdate()
  const form = useForm<Values>({ defaultValues: initialValues(org) })
  const { errors, isSubmitting } = form.formState
  const saveButton = useRef<HTMLButtonElement>(null)
  const [logo, setLogo] = useState(NO_LOGO_CHANGE)
  const [checkingLogo, setCheckingLogo] = useState(false)
  const [logoError, setLogoError] = useState<string | null>(null)
  const onCheckingLogo = useCallback((on: boolean) => setCheckingLogo(on), [])
  const [plan, scope3, country, state, sector, subSector, industry, employee] = useWatch({
    control: form.control,
    name: [
      'subscription',
      'scope3Selection',
      'country',
      'state',
      'sector',
      'subSector',
      'industry',
      'employee',
    ],
  })

  const preset = useOrgsFeatureMatrix({
    org: org?.id,
    plan: PLANS.find((p) => p === plan) ?? '',
    scope3: SCOPE3.find((s) => s === scope3) ?? '',
  })
  // A new preset (plan or Scope 3 changed) replaces the picks.
  const [matrix, setMatrix] = useState<Record<string, string>>({})
  const [shownPreset, setShownPreset] = useState(preset.data)
  if (preset.data !== shownPreset) {
    setShownPreset(preset.data)
    if (preset.data) setMatrix(preset.data.states)
  }

  const submit = (event: BaseSyntheticEvent) =>
    form.handleSubmit(async (values) => {
      const {
        siteLimit,
        userLimit,
        adminName,
        adminEmail,
        adminMobile,
        adminDesignation,
        ...rest
      } = values
      const common = {
        ...rest,
        siteLimit: limit(siteLimit),
        userLimit: limit(userLimit),
        // Only a custom plan keeps its own matrix; every other plan takes its preset.
        ...(values.subscription === 'custom' ? { featureAccess: matrix } : {}),
      }
      const file = logo.file ?? undefined
      setLogoError(null)
      try {
        if (org) {
          const payload = {
            ...common,
            id: org.id,
            orgCode: org.orgCode,
            ...(logo.remove ? { removeCompanyImage: true } : {}),
          }
          const saved = await update.mutateAsync({
            data: { payload: JSON.stringify(payload), file },
          })
          // Admin and Admin User changes wait for a Super Admin (202).
          toast.success(savedText(saved, ta('updated')))
          pulse(saveButton.current)
          await refreshApprovals()
        } else {
          const payload = { ...common, adminName, adminEmail, adminMobile, adminDesignation }
          const saved = await create.mutateAsync({
            data: { payload: JSON.stringify(payload), file },
          })
          if (mailFailed(saved)) toast.warning(ta('createdMailFailed'))
          else toast.success(ta('created'))
          pulse(saveButton.current)
        }
        await refresh()
        await navigate({ to: '/admin/organization' })
      } catch (error) {
        const logoProblem = error instanceof ApiError ? error.fieldErrors.logo : undefined
        if (logoProblem) setLogoError(logoProblem)
        if (showFieldErrors(error, form.setError, FIELDS)) {
          const refused = FIELDS.find((field) => form.getFieldState(field).error)
          if (refused) focusField('org', refused)
          toast.error(t('orgSettings.fieldsRequired'))
        } else {
          toast.error(errorMessage(error, t('common.somethingWrong')))
        }
      }
    })(event)

  const text = (name: keyof Values, options: { type?: string; wide?: boolean } = {}) => (
    <Field data-invalid={!!errors[name]} className={options.wide ? 'sm:col-span-2' : ''}>
      <FieldLabel htmlFor={`org-${name}`}>{t(`orgFields.${name}` as 'orgFields.city')}</FieldLabel>
      <Input
        id={`org-${name}`}
        type={options.type ?? 'text'}
        readOnly={name === 'orgCode' && !!org}
        aria-invalid={!!errors[name]}
        {...form.register(name)}
      />
      <FieldError errors={[errors[name]]} />
    </Field>
  )

  const select = (name: keyof Values, options: { value: string; label: string }[]) => (
    <Field data-invalid={!!errors[name]}>
      <FieldLabel htmlFor={`org-${name}`}>{t(`orgFields.${name}` as 'orgFields.city')}</FieldLabel>
      <Controller
        control={form.control}
        name={name}
        render={({ field }) => (
          <SimpleSelect
            id={`org-${name}`}
            value={String(field.value)}
            onChange={field.onChange}
            options={options}
            invalid={!!errors[name]}
          />
        )}
      />
      <FieldError errors={[errors[name]]} />
    </Field>
  )

  return (
    <form
      className="grid max-w-4xl animate-reveal gap-6"
      onSubmit={(e) => void submit(e)}
      noValidate
    >
      <Section title={ta('sections.profile')}>
        {text('orgCode')}
        {text('companyName')}
        {text('website', { type: 'url' })}
        {text('address', { wide: true })}
        <CountryStateFields
          idPrefix="org"
          labels={{ country: t('orgFields.country'), state: t('orgFields.state') }}
          country={country}
          state={state}
          onChange={(field, value) => form.setValue(field, value, { shouldDirty: true })}
          errors={errors}
        />
        {text('city')}
        {text('zipCode')}
        <BusinessFields
          idPrefix="org"
          values={{ sector, subSector, industry, employee }}
          onChange={(field, value) => {
            form.setValue(field, value, { shouldDirty: true })
            form.clearErrors(field)
          }}
          errors={errors}
        />
        <Field className="sm:col-span-2">
          <FieldLabel htmlFor="org-about">{t('orgFields.about')}</FieldLabel>
          <Textarea id="org-about" rows={3} {...form.register('about')} />
        </Field>
        <div className="grid gap-1.5 sm:col-span-2">
          <LogoField
            id="org-logo"
            label={t('logo.optionalLabel')}
            currentUrl={org?.logoUrl ?? null}
            value={logo}
            onChange={(next) => {
              setLogoError(null)
              setLogo(next)
            }}
            onChecking={onCheckingLogo}
            canRemove={!!org}
          />
          {logoError && <p className="text-sm text-destructive">{logoError}</p>}
        </div>
      </Section>
      <Section title={ta('sections.subscription')}>
        {select(
          'subscription',
          PLANS.map((p) => ({ value: p, label: t(`plans.${p}`) })),
        )}
        {text('expiryDate', { type: 'date' })}
        {text('siteLimit', { type: 'number' })}
        {text('userLimit', { type: 'number' })}
        {select(
          'measurementYear',
          MEASUREMENT_YEARS.map((y) => ({
            value: y,
            label: t(
              y === 'Calendar Year' ? 'orgSettings.calendarYear' : 'orgSettings.financialYear',
            ),
          })),
        )}
        {select(
          'scope3Selection',
          SCOPE3.map((s) => ({ value: s, label: t(`scope3.${s}`) })),
        )}
        <Controller
          control={form.control}
          name="makerCheckerEnabled"
          render={({ field }) => (
            <label className="flex w-fit cursor-pointer items-center gap-3 text-sm font-medium sm:col-span-2">
              <Switch checked={field.value} onCheckedChange={field.onChange} />
              {t('orgFields.makerChecker')}
            </label>
          )}
        />
      </Section>
      {!org && (
        <Section title={ta('sections.admin')}>
          {text('adminName')}
          {text('adminEmail', { type: 'email' })}
          {text('adminMobile', { type: 'tel' })}
          {text('adminDesignation')}
        </Section>
      )}
      <Card>
        <CardHeader>
          <CardTitle>{ta('sections.features')}</CardTitle>
        </CardHeader>
        <CardContent>
          {preset.data && (
            <FeatureMatrix
              catalog={preset.data.catalog}
              states={matrix}
              editable={plan === 'custom'}
              onChange={(key, state) => setMatrix((m) => ({ ...m, [key]: state }))}
            />
          )}
        </CardContent>
      </Card>
      <div className="flex gap-2">
        <Button ref={saveButton} type="submit" disabled={checkingLogo} pending={isSubmitting}>
          {isSubmitting ? t('common.saving') : t('common.save')}
        </Button>
        <Button variant="outline" render={<Link to="/admin/organization" />} nativeButton={false}>
          {t('common.cancel')}
        </Button>
      </div>
    </form>
  )
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      <CardContent className="grid grid-cols-1 gap-4 sm:grid-cols-2">{children}</CardContent>
    </Card>
  )
}

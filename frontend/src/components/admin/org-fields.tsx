import type { ReactNode } from 'react'
import { useTranslations } from 'use-intl'

import type { OrgDraft } from '@/components/admin/use-org-draft'
import { BusinessFields } from '@/components/business-fields'
import { CountryStateFields } from '@/components/geo-fields'
import { SimpleSelect } from '@/components/simple-select'
import { Badge } from '@/components/ui/badge'
import { Field, FieldError, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { Switch } from '@/components/ui/switch'
import { Textarea } from '@/components/ui/textarea'
import { useOrgFieldLabel } from '@/lib/admin/labels'
import {
  MEASUREMENT_YEARS,
  type OrgBlock,
  type OrgField,
  PLANS,
  SCOPE3,
} from '@/lib/admin/org-edits'

type TextField = Exclude<OrgField, 'makerCheckerEnabled'>

/** One block of an organization's form, for creating and for editing in place. */
export function OrgBlockFields({
  block,
  draft,
  creating = false,
}: {
  block: OrgBlock
  draft: OrgDraft
  /** Creating: the code can be typed, and nothing is marked as changed. */
  creating?: boolean
}) {
  const t = useTranslations('app')
  const tc = useTranslations('admin.customer')
  const labelOf = useOrgFieldLabel()
  const { values, errors, set } = draft

  const mark = (field: OrgField): ReactNode =>
    !creating &&
    draft.fields.includes(field) && (
      <Badge className="h-4 bg-accent px-1.5 text-accent-foreground">{tc('changed')}</Badge>
    )

  const wrap = (field: TextField, control: ReactNode, wide?: boolean) => (
    <Field data-invalid={!!errors[field]} className={wide ? 'sm:col-span-2' : undefined}>
      <FieldLabel htmlFor={`org-${field}`}>
        {labelOf(field)}
        {mark(field)}
      </FieldLabel>
      {control}
      <FieldError errors={[errors[field]]} />
    </Field>
  )

  const text = (
    field: TextField,
    options: { type?: string; wide?: boolean; readOnly?: boolean; placeholder?: string } = {},
  ) =>
    wrap(
      field,
      <Input
        id={`org-${field}`}
        type={options.type ?? 'text'}
        readOnly={options.readOnly}
        placeholder={options.placeholder}
        value={values[field]}
        onChange={(e) => set({ [field]: e.target.value })}
        aria-invalid={!!errors[field]}
      />,
      options.wide,
    )

  const select = (field: TextField, options: { value: string; label: string }[]) =>
    wrap(
      field,
      <SimpleSelect
        id={`org-${field}`}
        value={values[field]}
        onChange={(value) => set({ [field]: value })}
        options={options}
        invalid={!!errors[field]}
      />,
    )

  if (block === 'company') {
    return (
      <Fields>
        {text('orgCode', { readOnly: !creating })}
        {text('companyName')}
        {text('website', { type: 'url' })}
        <BusinessFields
          idPrefix="org"
          values={values}
          onChange={(field, value) => set({ [field]: value })}
          errors={errors}
          mark={mark}
        />
        {wrap(
          'about',
          <Textarea
            id="org-about"
            rows={3}
            value={values.about}
            onChange={(e) => set({ about: e.target.value })}
            aria-invalid={!!errors.about}
          />,
          true,
        )}
      </Fields>
    )
  }
  if (block === 'address') {
    return (
      <Fields>
        {text('address', { wide: true })}
        <CountryStateFields
          idPrefix="org"
          labels={{ country: labelOf('country'), state: labelOf('state') }}
          country={values.country}
          state={values.state}
          onChange={(field, value) => set({ [field]: value })}
          errors={errors}
          mark={mark}
        />
        {text('city')}
        {text('zipCode')}
      </Fields>
    )
  }
  return (
    <Fields>
      {select(
        'subscription',
        PLANS.map((plan) => ({ value: plan, label: t(`plans.${plan}`) })),
      )}
      {text('expiryDate', { type: 'date' })}
      {text('siteLimit', { type: 'number', placeholder: t('common.unlimited') })}
      {text('userLimit', { type: 'number', placeholder: t('common.unlimited') })}
      {select(
        'measurementYear',
        MEASUREMENT_YEARS.map((year) => ({
          value: year,
          label: t(
            year === 'Calendar Year' ? 'orgSettings.calendarYear' : 'orgSettings.financialYear',
          ),
        })),
      )}
      {select(
        'scope3Selection',
        SCOPE3.map((method) => ({ value: method, label: t(`scope3.${method}`) })),
      )}
      <div className="grid content-start gap-2 sm:col-span-2">
        <span id="org-maker-checker" className="flex gap-2 text-sm leading-snug font-medium">
          {labelOf('makerCheckerEnabled')}
          {mark('makerCheckerEnabled')}
        </span>
        <label className="flex min-h-8 w-fit cursor-pointer items-center gap-3 text-sm">
          <Switch
            id="org-makerCheckerEnabled"
            aria-labelledby="org-maker-checker"
            checked={values.makerCheckerEnabled}
            onCheckedChange={(makerCheckerEnabled) => set({ makerCheckerEnabled })}
          />
          {values.makerCheckerEnabled ? tc('on') : tc('off')}
        </label>
      </div>
    </Fields>
  )
}

function Fields({ children }: { children: ReactNode }) {
  return <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">{children}</div>
}

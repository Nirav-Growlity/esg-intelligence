import type { ReactNode } from 'react'
import { useTranslations } from 'use-intl'

import { SearchSelect } from '@/components/search-select'
import { Field, FieldError, FieldLabel } from '@/components/ui/field'
import { useCountryOptions, useStateOptions } from '@/lib/geo'

interface GeoFieldProps {
  id: string
  value: string
  onChange: (value: string) => void
  invalid?: boolean
  disabled?: boolean
}

/** Country by ISO code (ADR 0012). The form clears its state when this changes. */
export function CountryField(props: GeoFieldProps) {
  const t = useTranslations('sites.form')
  return (
    <SearchSelect
      {...props}
      options={useCountryOptions()}
      placeholder={t('selectCountry')}
      emptyText={t('noMatches')}
    />
  )
}

/** The states of the chosen country; optional, so it can be cleared. */
export function StateField({ country, ...props }: GeoFieldProps & { country: string }) {
  const t = useTranslations('sites.form')
  return (
    <SearchSelect
      {...props}
      options={useStateOptions(country)}
      placeholder={t('selectState')}
      emptyText={t('noMatches')}
      disabled={props.disabled || country === ''}
      clearable
    />
  )
}

/** Country and state side by side for a form; changing the country clears the state. */
export function CountryStateFields({
  idPrefix,
  labels,
  country,
  state,
  onChange,
  errors,
  disabled,
  mark,
}: {
  idPrefix: string
  labels: { country: string; state: string }
  country: string
  state: string
  onChange: (field: 'country' | 'state', value: string) => void
  errors: { country?: { message?: string }; state?: { message?: string } }
  disabled?: boolean
  /** Beside a field's label (the admin's "Changed"). */
  mark?: (field: 'country' | 'state') => ReactNode
}) {
  return (
    <>
      <Field data-invalid={!!errors.country}>
        <FieldLabel htmlFor={`${idPrefix}-country`}>
          {labels.country}
          {mark?.('country')}
        </FieldLabel>
        <CountryField
          id={`${idPrefix}-country`}
          value={country}
          onChange={(value) => {
            onChange('country', value)
            if (value !== country) onChange('state', '')
          }}
          invalid={!!errors.country}
          disabled={disabled}
        />
        <FieldError errors={[errors.country]} />
      </Field>
      <Field data-invalid={!!errors.state}>
        <FieldLabel htmlFor={`${idPrefix}-state`}>
          {labels.state}
          {mark?.('state')}
        </FieldLabel>
        <StateField
          id={`${idPrefix}-state`}
          country={country}
          value={state}
          onChange={(value) => onChange('state', value)}
          invalid={!!errors.state}
          disabled={disabled}
        />
        <FieldError errors={[errors.state]} />
      </Field>
    </>
  )
}

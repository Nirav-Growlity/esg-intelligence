import type { ReactNode } from 'react'
import { useTranslations } from 'use-intl'

import { useOrgsClassifications } from '@/api/generated/orgs/orgs'
import { SearchSelect } from '@/components/search-select'
import { SimpleSelect } from '@/components/simple-select'
import { Field, FieldError, FieldLabel } from '@/components/ui/field'
import { employeeLabel, EMPLOYEES } from '@/lib/employees'

export type BusinessField = 'sector' | 'subSector' | 'industry' | 'employee'

const options = (rows: { name: string }[] | undefined) =>
  (rows ?? []).map(({ name }) => ({ value: name, label: name }))

/** Sector, sub sector and industry from the ISIC list, each narrowing the next, and the number of
 * employees. The names are English in every language, as they are saved. */
export function BusinessFields({
  idPrefix,
  values,
  onChange,
  errors,
  locked,
  mark,
}: {
  idPrefix: string
  values: Record<BusinessField, string>
  onChange: (field: BusinessField, value: string) => void
  errors: Partial<Record<BusinessField, { message?: string }>>
  /** The three ISIC fields follow the list already, so only staff change them. */
  locked?: boolean
  /** Beside a field's label (the admin's "Changed"). */
  mark?: (field: BusinessField) => ReactNode
}) {
  const t = useTranslations('app')
  const tf = useTranslations('sites.form')
  const { data: list, isError } = useOrgsClassifications({
    query: { staleTime: Infinity, gcTime: Infinity },
  })
  const sector = list?.find((row) => row.name === values.sector)
  const subSector = sector?.subSectors.find((row) => row.name === values.subSector)
  // A row can hold the industry's code instead of its name.
  const industry = subSector?.industries.find((row) =>
    [row.name, row.code].includes(values.industry),
  )

  const pick = (field: 'sector' | 'subSector', value: string) => {
    if (value === values[field]) return
    onChange(field, value)
    if (field === 'sector') onChange('subSector', '')
    onChange('industry', '')
  }

  const isic = (
    field: 'sector' | 'subSector' | 'industry',
    value: string,
    rows: { name: string }[] | undefined,
    change: (value: string) => void,
    label?: string,
  ) => (
    <Field data-invalid={!!errors[field]}>
      <FieldLabel htmlFor={`${idPrefix}-${field}`}>
        {t(`orgFields.${field}`)}
        {mark?.(field)}
      </FieldLabel>
      <SearchSelect
        id={`${idPrefix}-${field}`}
        value={value}
        label={label}
        onChange={change}
        // Until the list arrives the saved value stands in for it.
        options={list ? options(rows) : options(value ? [{ name: value }] : [])}
        placeholder={t(`orgSelect.${field}`)}
        emptyText={tf('noMatches')}
        invalid={!!errors[field]}
        disabled={locked || (!!list && !rows)}
      />
      <FieldError
        errors={[
          field === 'sector' && isError ? { message: t('common.loadFailed') } : errors[field],
        ]}
      />
    </Field>
  )

  return (
    <>
      {isic(
        'sector',
        values.sector,
        list?.filter((row) => !row.legacy),
        (value) => pick('sector', value),
        sector?.name,
      )}
      {isic('subSector', values.subSector, sector?.subSectors, (value) => pick('subSector', value))}
      {isic('industry', industry?.name ?? values.industry, subSector?.industries, (value) =>
        onChange('industry', value),
      )}
      <Field data-invalid={!!errors.employee}>
        <FieldLabel htmlFor={`${idPrefix}-employee`}>
          {t('orgFields.employee')}
          {mark?.('employee')}
        </FieldLabel>
        <SimpleSelect
          id={`${idPrefix}-employee`}
          value={values.employee}
          onChange={(value) => onChange('employee', value)}
          options={EMPLOYEES.map((value) => ({ value, label: employeeLabel(value) }))}
          placeholder={t('orgSelect.employee')}
          invalid={!!errors.employee}
        />
        <FieldError errors={[errors.employee]} />
      </Field>
    </>
  )
}

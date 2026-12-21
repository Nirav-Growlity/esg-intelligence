import { Controller, useForm, useWatch } from 'react-hook-form'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import type { SiteRow } from '@/api/generated/model'
import { useSitesCreate, useSitesUpdate } from '@/api/generated/sites/sites'
import { CountryStateFields } from '@/components/geo-fields'
import { SimpleSelect } from '@/components/simple-select'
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
import { Textarea } from '@/components/ui/textarea'
import { savedText, useRefreshApprovals } from '@/lib/approvals/held'
import { errorMessage, showFieldErrors } from '@/lib/errors'
import { useRefreshSites, useSiteTypeOptions } from '@/lib/sites'

const FIELDS = [
  'siteCode',
  'siteName',
  'address',
  'landmark',
  'country',
  'state',
  'city',
  'zipCode',
  'type',
  'about',
] as const
type Values = Record<(typeof FIELDS)[number], string>

const EMPTY: Values = Object.fromEntries(FIELDS.map((f) => [f, ''])) as Values

const fromSite = (site: SiteRow): Values => ({
  siteCode: site.siteCode,
  siteName: site.name,
  address: site.address,
  landmark: site.landmark,
  country: site.country,
  state: site.state,
  city: site.city,
  zipCode: site.zipCode,
  type: site.type,
  about: site.about,
})

/** Create a site, or edit one when `site` is given. Staff name the org with `orgId`.
 * `onDone` runs once a save succeeds, before the dialog closes. */
export function SiteDialog({
  open,
  onOpenChange,
  site,
  orgId,
  onDone,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  site?: SiteRow
  orgId?: string
  onDone?: () => void
}) {
  const t = useTranslations('sites')
  const tc = useTranslations('app.common')
  const create = useSitesCreate()
  const update = useSitesUpdate()
  const refresh = useRefreshSites()
  const refreshApprovals = useRefreshApprovals()
  const typeOptions = useSiteTypeOptions()
  const form = useForm<Values>({ values: site ? fromSite(site) : EMPTY })
  const { errors, isSubmitting } = form.formState
  const [country, state] = useWatch({ control: form.control, name: ['country', 'state'] })
  const editing = site !== undefined

  const close = (next: boolean) => {
    if (!next) form.reset()
    onOpenChange(next)
  }

  const submit = form.handleSubmit(async (values) => {
    try {
      if (site) {
        // Today's dialog never sends the facility area, so an edit stores none (sites.md quirk).
        const saved = await update.mutateAsync({ data: { ...values, id: site.id } })
        toast.success(savedText(saved, t('updated')))
      } else {
        const saved = await create.mutateAsync({ data: { ...values, orgId } })
        toast.success(savedText(saved, t('created')))
      }
      // Admin and Admin User changes wait for a Super Admin (202).
      await Promise.all([refresh(orgId), refreshApprovals()])
      onDone?.()
      close(false)
    } catch (error) {
      if (!showFieldErrors(error, form.setError, FIELDS)) {
        toast.error(errorMessage(error, tc('somethingWrong')))
      }
    }
  })

  const text = (name: (typeof FIELDS)[number], options: { disabled?: boolean } = {}) => (
    <Field data-invalid={!!errors[name]}>
      <FieldLabel htmlFor={`site-${name}`}>{t(`form.${name}`)}</FieldLabel>
      <Input
        id={`site-${name}`}
        aria-invalid={!!errors[name]}
        disabled={options.disabled}
        inputMode={name === 'zipCode' ? 'numeric' : undefined}
        {...form.register(name)}
      />
      <FieldError errors={[errors[name]]} />
    </Field>
  )

  return (
    <Dialog open={open} onOpenChange={close}>
      <DialogContent className="sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>{editing ? t('form.editTitle') : t('form.createTitle')}</DialogTitle>
        </DialogHeader>
        <form
          id="site-form"
          className="grid max-h-[70svh] gap-4 overflow-y-auto px-0.5 sm:grid-cols-2"
          onSubmit={(e) => void submit(e)}
          noValidate
        >
          {/* The code is set once; an edit shows it and still sends it, as today. */}
          {text('siteCode', { disabled: editing })}
          {text('siteName')}
          <div className="sm:col-span-2">{text('address')}</div>
          {text('landmark')}
          <CountryStateFields
            idPrefix="site"
            labels={{ country: t('form.country'), state: t('form.state') }}
            country={country}
            state={state}
            onChange={(field, value) =>
              form.setValue(field, value, { shouldDirty: true, shouldValidate: false })
            }
            errors={errors}
          />
          {text('city')}
          {text('zipCode')}
          <Field data-invalid={!!errors.type}>
            <FieldLabel htmlFor="site-type">{t('form.type')}</FieldLabel>
            <Controller
              control={form.control}
              name="type"
              render={({ field }) => (
                <SimpleSelect
                  id="site-type"
                  value={field.value}
                  onChange={field.onChange}
                  options={typeOptions}
                  placeholder={t('form.selectType')}
                  invalid={!!errors.type}
                />
              )}
            />
            <FieldError errors={[errors.type]} />
          </Field>
          <Field data-invalid={!!errors.about} className="sm:col-span-2">
            <FieldLabel htmlFor="site-about">{t('form.about')}</FieldLabel>
            <Textarea id="site-about" rows={3} {...form.register('about')} />
            <FieldError errors={[errors.about]} />
          </Field>
        </form>
        <DialogFooter>
          <Button variant="outline" onClick={() => close(false)}>
            {tc('cancel')}
          </Button>
          <Button type="submit" form="site-form" pending={isSubmitting}>
            {isSubmitting
              ? editing
                ? tc('saving')
                : t('form.creating')
              : editing
                ? t('form.save')
                : t('form.create')}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

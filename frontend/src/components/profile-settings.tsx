import { zodResolver } from '@hookform/resolvers/zod'
import { useQueryClient } from '@tanstack/react-query'
import { type BaseSyntheticEvent, useRef } from 'react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'
import { z } from 'zod'

import {
  getAccountsSessionQueryKey,
  useAccountsChangeName,
  useAccountsChangePassword,
} from '@/api/generated/accounts/accounts'
import { PageHeader } from '@/components/page-header'
import { PasswordInput } from '@/components/password-input'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Field, FieldError, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { errorMessage, showFieldErrors } from '@/lib/errors'
import { pulse } from '@/lib/motion'
import { newPasswordRule } from '@/lib/password'
import { useSession } from '@/lib/session'

/** `/user/setting` and `/admin/user/setting`: the same two cards in either panel. */
export function ProfileSettings() {
  const t = useTranslations('app.profile')
  const session = useSession()
  return (
    <>
      <PageHeader title={t('title')} />
      <div className="grid max-w-2xl gap-6">
        <NameCard name={session.user.name} />
        <PasswordCard />
      </div>
    </>
  )
}

function NameCard({ name }: { name: string }) {
  const t = useTranslations('app')
  const queryClient = useQueryClient()
  const changeName = useAccountsChangeName()
  const schema = z.object({
    name: z
      .string()
      .min(1, t('profile.validation.nameRequired'))
      .min(3, t('profile.validation.nameShort'))
      .max(50, t('profile.validation.nameLong')),
  })
  const form = useForm<z.infer<typeof schema>>({
    resolver: zodResolver(schema),
    values: { name },
  })
  const { errors, isSubmitting, isDirty } = form.formState
  const saveButton = useRef<HTMLButtonElement>(null)

  const submit = (event: BaseSyntheticEvent) =>
    form.handleSubmit(async (values) => {
      try {
        await changeName.mutateAsync({ data: values })
        await queryClient.invalidateQueries({ queryKey: getAccountsSessionQueryKey() })
        toast.success(t('profile.nameUpdated'))
        pulse(saveButton.current)
      } catch (error) {
        if (!showFieldErrors(error, form.setError, ['name'])) {
          toast.error(errorMessage(error, t('common.somethingWrong')))
        }
      }
    })(event)

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t('profile.nameCard')}</CardTitle>
      </CardHeader>
      <CardContent>
        <form className="grid gap-4" onSubmit={(e) => void submit(e)} noValidate>
          <Field data-invalid={!!errors.name}>
            <FieldLabel htmlFor="profile-name">{t('profile.nameLabel')}</FieldLabel>
            <Input
              id="profile-name"
              autoComplete="name"
              aria-invalid={!!errors.name}
              {...form.register('name')}
            />
            <FieldError errors={[errors.name]} />
          </Field>
          <Button
            ref={saveButton}
            type="submit"
            disabled={!isDirty}
            pending={isSubmitting}
            className="w-fit"
          >
            {isSubmitting ? t('common.saving') : t('common.save')}
          </Button>
        </form>
      </CardContent>
    </Card>
  )
}

function PasswordCard() {
  const t = useTranslations('app')
  const tv = useTranslations('auth.validation')
  const changePassword = useAccountsChangePassword()
  const schema = z
    .object({
      currentPassword: z
        .string()
        .min(1, t('profile.validation.currentRequired'))
        .max(50, t('profile.validation.currentMax')),
      newPassword: newPasswordRule(tv),
      confirm: z.string().min(1, tv('confirmRequired')),
    })
    .refine((data) => data.newPassword === data.confirm, {
      path: ['confirm'],
      error: t('profile.validation.mismatch'),
    })
  const form = useForm<z.infer<typeof schema>>({
    resolver: zodResolver(schema),
    defaultValues: { currentPassword: '', newPassword: '', confirm: '' },
  })
  const { errors, isSubmitting } = form.formState
  const saveButton = useRef<HTMLButtonElement>(null)

  const submit = (event: BaseSyntheticEvent) =>
    form.handleSubmit(async ({ currentPassword, newPassword }) => {
      try {
        await changePassword.mutateAsync({ data: { currentPassword, newPassword } })
        toast.success(t('profile.passwordUpdated'))
        pulse(saveButton.current)
        form.reset()
      } catch (error) {
        if (!showFieldErrors(error, form.setError, ['currentPassword', 'newPassword'])) {
          toast.error(errorMessage(error, t('common.somethingWrong')))
          form.reset()
        }
      }
    })(event)

  const fields = [
    { name: 'currentPassword', label: t('profile.currentPassword'), auto: 'current-password' },
    { name: 'newPassword', label: t('profile.newPassword'), auto: 'new-password' },
    { name: 'confirm', label: t('profile.confirmPassword'), auto: 'new-password' },
  ] as const

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t('profile.passwordCard')}</CardTitle>
      </CardHeader>
      <CardContent>
        <form className="grid gap-4" onSubmit={(e) => void submit(e)} noValidate>
          {fields.map(({ name, label, auto }) => (
            <Field key={name} data-invalid={!!errors[name]}>
              <FieldLabel htmlFor={`profile-${name}`}>{label}</FieldLabel>
              <PasswordInput
                id={`profile-${name}`}
                autoComplete={auto}
                aria-invalid={!!errors[name]}
                {...form.register(name)}
              />
              <FieldError errors={[errors[name]]} />
            </Field>
          ))}
          <Button ref={saveButton} type="submit" pending={isSubmitting} className="w-fit">
            {isSubmitting ? t('common.saving') : t('common.save')}
          </Button>
        </form>
      </CardContent>
    </Card>
  )
}

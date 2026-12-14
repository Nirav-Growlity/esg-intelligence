import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { useTranslations } from 'use-intl'
import type { z } from 'zod'

import { PasswordInput } from '@/components/password-input'
import { Button } from '@/components/ui/button'
import { Field, FieldError, FieldLabel } from '@/components/ui/field'
import { newPasswordForm } from '@/lib/password'

type Values = z.infer<ReturnType<typeof newPasswordForm>>
export type FieldErrors = Partial<Record<keyof Values, string>>

/** New password and confirmation, for the reset link and the invitation link. `onSave`
 * returns the server's field errors, if any, to show under the inputs. */
export function NewPasswordForm({
  onSave,
}: {
  onSave: (password: string) => Promise<FieldErrors>
}) {
  const t = useTranslations('auth')
  const form = useForm<Values>({
    resolver: zodResolver(newPasswordForm(useTranslations('auth.validation'))),
    defaultValues: { password: '', confirm: '' },
  })
  const { errors, isSubmitting } = form.formState

  const submit = form.handleSubmit(async ({ password }) => {
    const fieldErrors = await onSave(password)
    Object.entries(fieldErrors).forEach(([field, message], index) => {
      form.setError(field as keyof Values, { message }, { shouldFocus: index === 0 })
    })
  })

  return (
    <form className="grid gap-4" onSubmit={(e) => void submit(e)} noValidate>
      <Field data-invalid={!!errors.password}>
        <FieldLabel htmlFor="new-password">{t('resetPassword.newPasswordLabel')}</FieldLabel>
        <PasswordInput
          id="new-password"
          autoComplete="new-password"
          aria-invalid={!!errors.password}
          {...form.register('password')}
        />
        <FieldError errors={[errors.password]} />
      </Field>
      <Field data-invalid={!!errors.confirm}>
        <FieldLabel htmlFor="confirm-password">
          {t('resetPassword.confirmPasswordLabel')}
        </FieldLabel>
        <PasswordInput
          id="confirm-password"
          autoComplete="new-password"
          aria-invalid={!!errors.confirm}
          {...form.register('confirm')}
        />
        <FieldError errors={[errors.confirm]} />
      </Field>
      <Button type="submit" size="lg" disabled={isSubmitting} className="mt-2 w-full">
        {isSubmitting ? t('resetPassword.saving') : t('resetPassword.submitButton')}
      </Button>
    </form>
  )
}

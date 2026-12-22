import { zodResolver } from '@hookform/resolvers/zod'
import { useQueryClient } from '@tanstack/react-query'
import { KeyRound, Pencil } from 'lucide-react'
import { type BaseSyntheticEvent, useState } from 'react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'
import { z } from 'zod'

import {
  getAccountsSessionQueryKey,
  useAccountsChangeName,
  useAccountsChangePassword,
} from '@/api/generated/accounts/accounts'
import { PasswordInput } from '@/components/password-input'
import { PersonAvatar } from '@/components/person-avatar'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Field, FieldError, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { errorMessage, showFieldErrors } from '@/lib/errors'
import { onEscape } from '@/lib/keys'
import { newPasswordRule } from '@/lib/password'
import { useSession } from '@/lib/session'

/** The person's own name and password, in either panel. */
export function ProfileCard() {
  const t = useTranslations('app')
  const { user, org, staff } = useSession()
  const role = org ? user.role : (staff?.role ?? user.role)
  const [editingName, setEditingName] = useState(false)
  const [changing, setChanging] = useState(false)
  return (
    <div className="rounded-xl border bg-card">
      <div className="flex flex-wrap items-center gap-4 p-5">
        <PersonAvatar name={user.name || user.email} className="size-14 text-lg" />
        <div className="grid min-w-52 flex-1 gap-0.5">
          {editingName ? (
            <NameForm name={user.name} onDone={() => setEditingName(false)} />
          ) : (
            <>
              <div className="flex items-center gap-1">
                <span className="truncate text-base font-medium">{user.name}</span>
                <Button
                  variant="ghost"
                  size="icon"
                  aria-label={`${t('common.edit')}: ${t('profile.nameLabel')}`}
                  onClick={() => setEditingName(true)}
                >
                  <Pencil />
                </Button>
              </div>
              <span className="truncate text-muted-foreground">{user.email}</span>
            </>
          )}
        </div>
        <Badge variant="secondary" className="font-normal">
          {t(`roles.${role}` as 'roles.user')}
        </Badge>
      </div>
      <div className="border-t px-5 py-3">
        <div className="flex min-h-9 items-center gap-2">
          <KeyRound className="size-4 text-muted-foreground" aria-hidden />
          <span className="flex-1 font-medium">{t('profile.passwordCard')}</span>
          {!changing && (
            <Button
              variant="outline"
              aria-label={`${t('profile.change')}: ${t('profile.passwordCard')}`}
              onClick={() => setChanging(true)}
            >
              {t('profile.change')}
            </Button>
          )}
        </div>
        {changing && <PasswordForm onDone={() => setChanging(false)} />}
      </div>
    </div>
  )
}

function NameForm({ name, onDone }: { name: string; onDone: () => void }) {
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
    defaultValues: { name },
  })
  const { errors, isSubmitting, isDirty } = form.formState

  const submit = (event: BaseSyntheticEvent) =>
    form.handleSubmit(async (values) => {
      try {
        await changeName.mutateAsync({ data: values })
        await queryClient.invalidateQueries({ queryKey: getAccountsSessionQueryKey() })
        toast.success(t('profile.nameUpdated'))
        onDone()
      } catch (error) {
        if (!showFieldErrors(error, form.setError, ['name'])) {
          toast.error(errorMessage(error, t('common.somethingWrong')))
        }
      }
    })(event)

  return (
    <form onSubmit={(e) => void submit(e)} onKeyDown={onEscape(onDone)} noValidate>
      <Field data-invalid={!!errors.name}>
        <div className="flex flex-wrap items-center gap-2">
          <Input
            aria-label={t('profile.nameLabel')}
            autoComplete="name"
            autoFocus
            aria-invalid={!!errors.name}
            className="min-w-40 flex-1"
            {...form.register('name')}
          />
          <Button type="submit" disabled={!isDirty} pending={isSubmitting}>
            {isSubmitting ? t('common.saving') : t('common.save')}
          </Button>
          <Button variant="outline" onClick={onDone}>
            {t('common.cancel')}
          </Button>
        </div>
        <FieldError errors={[errors.name]} />
      </Field>
    </form>
  )
}

function PasswordForm({ onDone }: { onDone: () => void }) {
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

  const submit = (event: BaseSyntheticEvent) =>
    form.handleSubmit(async ({ currentPassword, newPassword }) => {
      try {
        await changePassword.mutateAsync({ data: { currentPassword, newPassword } })
        toast.success(t('profile.passwordUpdated'))
        onDone()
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
    <form
      className="grid animate-reveal gap-4 pt-2 pb-2 sm:grid-cols-3"
      onSubmit={(e) => void submit(e)}
      onKeyDown={onEscape(onDone)}
      noValidate
    >
      {fields.map(({ name, label, auto }, index) => (
        <Field key={name} data-invalid={!!errors[name]}>
          <FieldLabel htmlFor={`profile-${name}`}>{label}</FieldLabel>
          <PasswordInput
            id={`profile-${name}`}
            autoComplete={auto}
            autoFocus={index === 0}
            aria-invalid={!!errors[name]}
            {...form.register(name)}
          />
          <FieldError errors={[errors[name]]} />
        </Field>
      ))}
      <div className="flex gap-2 sm:col-span-3">
        <Button type="submit" pending={isSubmitting}>
          {isSubmitting ? t('common.saving') : t('common.save')}
        </Button>
        <Button variant="outline" onClick={onDone}>
          {t('common.cancel')}
        </Button>
      </div>
    </form>
  )
}

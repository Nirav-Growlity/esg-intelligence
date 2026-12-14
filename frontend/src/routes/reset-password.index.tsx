import { zodResolver } from '@hookform/resolvers/zod'
import { createFileRoute, Link, useNavigate } from '@tanstack/react-router'
import { TriangleAlert } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'
import { z } from 'zod'

import { requestPasswordReset } from '@/api/auth'
import { AuthLayout } from '@/components/auth-layout'
import { Button } from '@/components/ui/button'
import { Field, FieldError, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { emailRule } from '@/lib/password'

const INVALID_TOKEN = 'INVALID_TOKEN'

export const Route = createFileRoute('/reset-password/')({
  validateSearch: (search): { error?: typeof INVALID_TOKEN } =>
    search.error === INVALID_TOKEN ? { error: INVALID_TOKEN } : {},
  component: ForgotPasswordPage,
})

function ForgotPasswordPage() {
  const t = useTranslations('auth.forgotPassword')
  const tv = useTranslations('auth.validation')
  const tl = useTranslations('auth.login')
  const { error } = Route.useSearch()
  const navigate = useNavigate()
  const schema = z.object({ email: emailRule(tv) })
  const form = useForm<z.infer<typeof schema>>({
    resolver: zodResolver(schema),
    defaultValues: { email: '' },
  })
  const { errors, isSubmitting } = form.formState

  const submit = form.handleSubmit(async ({ email }) => {
    try {
      const outcome = await requestPasswordReset(email)
      if (!outcome.ok) return void toast.error(outcome.errors[0]?.message ?? t('sendError'))
      // Same reply whether or not the email has an account.
      toast.success(t('mailSent'))
      await navigate({ to: '/login' })
    } catch {
      toast.error(t('sendError'))
    }
  })

  return (
    <AuthLayout title={t('title')}>
      {error && (
        <div
          role="alert"
          className="flex gap-3 rounded-[14px] bg-warning/10 p-4 text-sm text-foreground"
        >
          <TriangleAlert className="mt-0.5 size-4 shrink-0 text-warning" aria-hidden />
          <div className="grid gap-1">
            <p className="font-semibold">{t('linkExpiredTitle')}</p>
            <p className="text-muted-foreground">{t('linkExpiredDesc')}</p>
          </div>
        </div>
      )}
      <form className="grid gap-4" onSubmit={(e) => void submit(e)} noValidate>
        <Field data-invalid={!!errors.email}>
          <FieldLabel htmlFor="email">{tl('emailLabel')}</FieldLabel>
          <Input
            id="email"
            type="email"
            autoComplete="username"
            aria-invalid={!!errors.email}
            {...form.register('email')}
          />
          <FieldError errors={[errors.email]} />
        </Field>
        <Button type="submit" size="lg" disabled={isSubmitting} className="mt-2 w-full">
          {isSubmitting ? t('sending') : t('submitButton')}
        </Button>
      </form>
      <Link
        to="/login"
        className="text-center text-sm font-medium text-primary underline-offset-4 hover:underline"
      >
        {t('backToSignIn')}
      </Link>
    </AuthLayout>
  )
}

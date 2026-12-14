import { createFileRoute, redirect, useNavigate } from '@tanstack/react-router'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { checkResetKey, resetPassword } from '@/api/auth'
import { AuthLayout } from '@/components/auth-layout'
import { NewPasswordForm } from '@/components/new-password-form'

const EXPIRED = { to: '/reset-password', search: { error: 'INVALID_TOKEN' } } as const

export const Route = createFileRoute('/reset-password/$key')({
  // A used or expired link goes straight to the request form with the expired notice.
  beforeLoad: async ({ params }) => {
    if (!(await checkResetKey(params.key).catch(() => true))) throw redirect(EXPIRED)
  },
  component: ResetPasswordPage,
})

function ResetPasswordPage() {
  const t = useTranslations('auth.resetPassword')
  const { key } = Route.useParams()
  const navigate = useNavigate()

  const save = async (password: string) => {
    try {
      const outcome = await resetPassword({ key, password })
      if (outcome.ok) {
        toast.success(t('updateSuccess'))
        await navigate({ to: '/login' })
        return {}
      }
      const passwordError = outcome.errors.find((e) => e.param === 'password')
      if (passwordError) return { password: passwordError.message }
      toast.error(t('expiredToken'))
      await navigate(EXPIRED)
    } catch {
      toast.error(t('updateFailed'))
    }
    return {}
  }

  return (
    <AuthLayout title={t('title')} footer={false}>
      <NewPasswordForm onSave={save} />
    </AuthLayout>
  )
}

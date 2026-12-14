import { createFileRoute, Link, useNavigate, useRouter } from '@tanstack/react-router'
import { TriangleAlert } from 'lucide-react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { ApiError } from '@/api/fetcher'
import {
  accountsAcceptInvitation,
  accountsCheckInvitation,
} from '@/api/generated/accounts/accounts'
import { AuthLayout } from '@/components/auth-layout'
import { NewPasswordForm } from '@/components/new-password-form'
import { errorMessage } from '@/lib/errors'

export const Route = createFileRoute('/invitation/$token')({
  loader: async ({ params }) => (await accountsCheckInvitation({ token: params.token })).valid,
  component: InvitationPage,
})

function InvitationPage() {
  const t = useTranslations('auth.invitation')
  const { token } = Route.useParams()
  const valid = Route.useLoaderData()
  const navigate = useNavigate()
  const router = useRouter()

  const save = async (password: string) => {
    try {
      await accountsAcceptInvitation({ token, password, confirmPassword: password })
      toast.success(t('success'))
      await navigate({ to: '/login' })
    } catch (error) {
      const fields = error instanceof ApiError ? error.fieldErrors : {}
      if (fields.password) return { password: fields.password }
      toast.error(errorMessage(error, t('failed')))
      // The link may have expired meanwhile: check it again to show the expired state.
      await router.invalidate()
    }
    return {}
  }

  return (
    <AuthLayout title={t('title')} footer={false}>
      {valid ? (
        <NewPasswordForm onSave={save} />
      ) : (
        <div role="alert" className="grid gap-4">
          <div className="flex gap-3 rounded-[14px] bg-warning/10 p-4 text-sm">
            <TriangleAlert className="mt-0.5 size-4 shrink-0 text-warning" aria-hidden />
            <div className="grid gap-1">
              <p className="font-semibold">{t('expiredTitle')}</p>
              <p className="text-muted-foreground">{t('expiredDesc')}</p>
            </div>
          </div>
          <Link
            to="/reset-password"
            className="text-center text-sm font-medium text-primary underline-offset-4 hover:underline"
          >
            {t('resetLink')}
          </Link>
        </div>
      )}
    </AuthLayout>
  )
}

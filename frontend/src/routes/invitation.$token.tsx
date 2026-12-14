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
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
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
        <div className="grid gap-4">
          <Alert className="rounded-[14px] border-transparent bg-warning/10 p-4 *:[svg]:text-warning">
            <TriangleAlert aria-hidden />
            <AlertTitle>{t('expiredTitle')}</AlertTitle>
            <AlertDescription>{t('expiredDesc')}</AlertDescription>
          </Alert>
          <Button variant="link" nativeButton={false} render={<Link to="/reset-password" />}>
            {t('resetLink')}
          </Button>
        </div>
      )}
    </AuthLayout>
  )
}

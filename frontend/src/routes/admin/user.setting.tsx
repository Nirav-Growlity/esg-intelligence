import { createFileRoute } from '@tanstack/react-router'
import { useTranslations } from 'use-intl'

import { PageHeader } from '@/components/page-header'
import { ProfileCard } from '@/components/profile-settings'

export const Route = createFileRoute('/admin/user/setting')({ component: AdminProfile })

function AdminProfile() {
  const t = useTranslations('app.userMenu')
  return (
    <>
      <PageHeader title={t('profile')} />
      <div className="max-w-3xl">
        <ProfileCard />
      </div>
    </>
  )
}

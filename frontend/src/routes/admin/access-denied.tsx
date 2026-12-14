import { createFileRoute } from '@tanstack/react-router'
import { ShieldX } from 'lucide-react'
import { useTranslations } from 'use-intl'

import { DeadEnd } from '@/components/dead-end'

export const Route = createFileRoute('/admin/access-denied')({ component: AccessDenied })

function AccessDenied() {
  const t = useTranslations('app.accessDenied')
  return <DeadEnd icon={ShieldX} title={t('title')} body={t('body')} />
}

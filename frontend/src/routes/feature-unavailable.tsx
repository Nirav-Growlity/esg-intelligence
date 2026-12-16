import { createFileRoute, Link } from '@tanstack/react-router'
import { Lock } from 'lucide-react'
import { useTranslations } from 'use-intl'

import { DeadEnd } from '@/components/dead-end'
import { buttonVariants } from '@/components/ui/button'

export const Route = createFileRoute('/feature-unavailable')({ component: FeatureUnavailable })

function FeatureUnavailable() {
  const t = useTranslations('app.featureUnavailable')
  return (
    <main className="min-h-svh bg-background px-4">
      <DeadEnd
        icon={Lock}
        label={t('label')}
        title={t('title')}
        body={t('body')}
        action={
          <Link to="/" className={buttonVariants()}>
            {t('home')}
          </Link>
        }
      />
    </main>
  )
}

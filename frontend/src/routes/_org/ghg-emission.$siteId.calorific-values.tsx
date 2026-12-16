import { createFileRoute, Link, redirect } from '@tanstack/react-router'
import { ArrowLeft } from 'lucide-react'
import { useTranslations } from 'use-intl'

import { useIntensityFuelCvSettings } from '@/api/generated/intensity/intensity'
import { CvSettings } from '@/components/intensity/cv-settings'
import { PageHeader } from '@/components/page-header'
import { buttonVariants } from '@/components/ui/button'
import { effectiveState } from '@/lib/access'
import { featuresQuery } from '@/lib/session'

/** A site's own calorific values (today's CV settings on the site's energy page, which is
 * outside the first release): GHG and the energy dashboard must be on, as today. */
export const Route = createFileRoute('/_org/ghg-emission/$siteId/calorific-values')({
  beforeLoad: async ({ context }) => {
    const features = await context.queryClient.query(featuresQuery)
    const on = (key: string) => effectiveState(features, key) === 'enabled'
    if (!on('ghg') || !on('dashboards.environment.energy')) {
      throw redirect({ to: '/feature-unavailable' })
    }
  },
  component: CalorificValuesPage,
})

function CalorificValuesPage() {
  const t = useTranslations('intensity')
  const { siteId } = Route.useParams()
  // The same query the table reads, so the name costs no extra request.
  const siteName = useIntensityFuelCvSettings({ siteId }).data?.siteName
  return (
    <>
      <PageHeader
        title={t('cv.title')}
        actions={
          <Link
            to="/ghg-emission/dashboard/$site"
            params={{ site: siteId }}
            className={buttonVariants({ variant: 'ghost', size: 'sm' })}
          >
            <ArrowLeft data-icon="inline-start" />
            {t('site.title')}
          </Link>
        }
      />
      {siteName && <p className="-mt-4 mb-6 text-sm text-muted-foreground">{siteName}</p>}
      <CvSettings siteId={siteId} />
    </>
  )
}

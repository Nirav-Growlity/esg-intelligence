import { createFileRoute, Link } from '@tanstack/react-router'
import { ArrowLeft } from 'lucide-react'
import { useTranslations } from 'use-intl'

import { useSitesList } from '@/api/generated/sites/sites'
import { SiteFigures } from '@/components/intensity/site-figures'
import { PageHeader } from '@/components/page-header'
import { buttonVariants } from '@/components/ui/button'

/** A site's monthly operating figures (ADR 0019): the small screen behind site intensity on the
 * GHG dashboard. Anyone who reaches the site may enter them, as today; the server checks. */
export const Route = createFileRoute('/_org/ghg-emission/$siteId/operating-figures')({
  component: OperatingFiguresPage,
})

function OperatingFiguresPage() {
  const t = useTranslations('intensity')
  const { siteId } = Route.useParams()
  const sites = useSitesList()
  const site = sites.data?.items.find((s) => s.id === siteId)
  return (
    <>
      <PageHeader
        title={t('siteFigures.title')}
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
      {site && <p className="-mt-4 mb-6 text-sm text-muted-foreground">{site.name}</p>}
      <SiteFigures siteId={siteId} />
    </>
  )
}

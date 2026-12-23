import { Link } from '@tanstack/react-router'
import type { ReactNode } from 'react'
import { useTranslations } from 'use-intl'

import { useSitesList } from '@/api/generated/sites/sites'
import { JumpBar, QuestionList } from '@/components/ghg/scope-nav'
import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbLink,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from '@/components/ui/breadcrumb'
import { Empty, EmptyDescription } from '@/components/ui/empty'
import { pageScope, type Place } from '@/lib/ghg/place'
import { useQuestionList } from '@/lib/ghg/question-list'
import { cn } from '@/lib/utils'

/** The frame of every page of one site's GHG data (ADR 0034, ADR 0036): the breadcrumb, then the
 * question list beside the page, or folded into the button above it. */
export function SiteShell({
  place,
  name,
  actions,
  after,
  children,
}: {
  place: Place
  /** The page, at the end of the breadcrumb. */
  name: string
  /** Beside the breadcrumb. */
  actions?: ReactNode
  /** Under both columns. */
  after?: ReactNode
  children: ReactNode
}) {
  const t = useTranslations('ghg')
  const { siteId, month, year, page } = place
  const sites = useSitesList({ month, year })
  const site = sites.data?.items.find((s) => s.id === siteId)
  const folded = useQuestionList((s) => s.folded)
  const scope = pageScope(page)

  if (sites.isSuccess && !site) return <SiteMissing />

  return (
    <>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <Breadcrumb>
          <BreadcrumbList>
            <BreadcrumbItem>
              <BreadcrumbLink
                render={<Link to="/sites" search={{ month: String(month), year: String(year) }} />}
              >
                {site?.name ?? t('page.sites')}
              </BreadcrumbLink>
            </BreadcrumbItem>
            <BreadcrumbSeparator />
            {scope && (
              <>
                <BreadcrumbItem>{t(`scopes.${scope}`)}</BreadcrumbItem>
                <BreadcrumbSeparator />
              </>
            )}
            <BreadcrumbItem>
              <BreadcrumbPage>{name}</BreadcrumbPage>
            </BreadcrumbItem>
          </BreadcrumbList>
        </Breadcrumb>
        {actions}
      </div>

      <div className={cn('mb-4', !folded && 'lg:hidden')}>
        <JumpBar {...place} />
      </div>

      <div className={cn('mb-6 grid gap-6', !folded && 'lg:grid-cols-[16rem_minmax(0,1fr)]')}>
        {!folded && (
          <aside className="hidden lg:block">
            <div className="sticky top-20">
              <QuestionList key={scope ?? page.kind} {...place} />
            </div>
          </aside>
        )}
        <div className="grid min-w-0 content-start gap-6">{children}</div>
      </div>
      {after}
    </>
  )
}

/** The site isn't among the ones this person can open. */
export function SiteMissing() {
  const t = useTranslations('ghg')
  return (
    <Empty className="p-6">
      <EmptyDescription>{t('page.siteMissing')}</EmptyDescription>
    </Empty>
  )
}

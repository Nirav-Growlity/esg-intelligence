import type { ReactNode } from 'react'
import { useTranslations } from 'use-intl'

import type { OrgDetail, OrgRow } from '@/api/generated/model'
import { ExpiryBadge, PlanBadge } from '@/components/admin/org-badges'
import { useLimitText } from '@/lib/admin/labels'
import { useFormatDate } from '@/lib/format'
import { useCountryName } from '@/lib/geo'

/** An organization in one line: code, place, plan, expiry, and use of its limits. */
export function OrgLine({
  org,
  counts,
  children,
}: {
  org: Pick<OrgRow | OrgDetail, 'orgCode' | 'city' | 'country' | 'subscription' | 'expiryDate'>
  counts?: Pick<OrgRow, 'sitesCount' | 'siteLimit' | 'usersCount' | 'userLimit'>
  children?: ReactNode
}) {
  const t = useTranslations('admin.customer')
  const formatDate = useFormatDate()
  const countryName = useCountryName()
  const limitText = useLimitText()
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5 text-sm tabular-nums">
      <span className="text-muted-foreground">
        {[org.orgCode, org.city, org.country && countryName(org.country)]
          .filter(Boolean)
          .join(', ')}
      </span>
      <PlanBadge plan={org.subscription} />
      <span className="flex flex-wrap items-center gap-x-1.5">
        <span className="text-muted-foreground">{t('expires')}</span>
        {formatDate(org.expiryDate)}
        <ExpiryBadge date={org.expiryDate} />
      </span>
      {counts && (
        <>
          <span>
            <span className="text-muted-foreground">{t('sections.sites')}</span>{' '}
            {limitText(counts.sitesCount, counts.siteLimit)}
          </span>
          <span>
            <span className="text-muted-foreground">{t('sections.users')}</span>{' '}
            {limitText(counts.usersCount, counts.userLimit)}
          </span>
        </>
      )}
      {children}
    </div>
  )
}

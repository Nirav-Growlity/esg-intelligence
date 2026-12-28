import { Link } from '@tanstack/react-router'
import { ArrowRight } from 'lucide-react'
import type { ReactNode } from 'react'
import { useTranslations } from 'use-intl'

import type { LinkPart } from '@/api/generated/model'
import { EntryLink } from '@/components/ghg/entry-link'
import { buttonVariants } from '@/components/ui/button'
import { openAddData } from '@/lib/assistant/add-data'
import { dashboardSearch, periodSearch, settingsSection } from '@/lib/assistant/place'
import { useMonths } from '@/lib/assistant/use-labels'
import { ALL_SITES } from '@/lib/dashboard/sites'
import { SITE_SUMMARY_ROUTE } from '@/lib/ghg/summary'
import { useStepNames } from '@/lib/ghg/use-step-names'
import { useSession } from '@/lib/session'
import { useOpenSettings } from '@/lib/settings'

import { useLeavePanel } from './use-leave-panel'

const lookOf = (label: string) => ({
  className: buttonVariants({
    variant: 'outline',
    className: 'justify-self-start text-left pointer-coarse:min-h-11',
  }),
  children: (
    <>
      {label}
      <ArrowRight data-icon="inline-end" aria-hidden />
    </>
  ),
})

/** The page a link names. The server only gives keys, so an unknown one shows nothing. */
export function AnswerLink({ link }: { link: LinkPart }) {
  const t = useTranslations('assistant.links')
  const ta = useTranslations('assistant.addData')
  const documents = useSession().org?.documentsEnabled
  const { listName } = useStepNames(new Date().getFullYear(), false)
  const months = useMonths()
  const openSettings = useOpenSettings()
  const leave = useLeavePanel()

  if (link.page === 'add-data') {
    return (
      documents && <button type="button" {...lookOf(ta('open'))} onClick={() => openAddData()} />
    )
  }

  const name =
    link.page === 'entries' && link.questionCode
      ? [listName(link.questionCode), link.start && months.one(link.start)]
          .filter(Boolean)
          .join(', ')
      : t.has(link.page)
        ? t(link.page)
        : null
  if (name === null) return null
  const look = lookOf(link.site ? t('at', { page: name, site: link.site.name }) : name)
  const section = settingsSection(link)
  // Settings open over the page, at no address of their own.
  if (section) {
    return (
      <button
        type="button"
        {...look}
        onClick={() => {
          leave()
          openSettings({ section })
        }}
      />
    )
  }
  return <PageLink link={link} {...look} onClick={leave} />
}

interface Look {
  className: string
  children: ReactNode
  onClick: () => void
}

function PageLink({ link, ...look }: { link: LinkPart } & Look) {
  const { site, start, end } = link
  switch (link.page) {
    case 'dashboard':
      return (
        <Link
          to="/ghg-emission/dashboard/$site"
          params={{ site: site?.id ?? ALL_SITES }}
          search={dashboardSearch(start, end)}
          {...look}
        />
      )
    case 'site-summary':
      return site ? (
        <Link
          to={SITE_SUMMARY_ROUTE}
          params={{ siteId: site.id }}
          search={dashboardSearch(start, end)}
          {...look}
        />
      ) : null
    case 'entries':
      return site && link.questionCode && start ? (
        <EntryLink
          siteId={site.id}
          step={{ code: link.questionCode, methodology: link.methodology || undefined }}
          search={periodSearch(start)}
          {...look}
        />
      ) : null
    case 'sites':
      return <Link to="/sites" search={start ? periodSearch(start) : {}} {...look} />
    case 'intensity':
      return <Link to="/intensity-metrics" {...look} />
    case 'report':
      return <Link to="/ghg-emission/report" {...look} />
    case 'approvals':
      return <Link to="/approval/pending-review" {...look} />
    case 'notifications':
      return <Link to="/notifications" {...look} />
    default:
      return null
  }
}

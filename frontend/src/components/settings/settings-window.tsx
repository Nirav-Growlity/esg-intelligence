import { Dialog as DialogPrimitive } from '@base-ui/react/dialog'
import { useRouter, useRouterState } from '@tanstack/react-router'
import { Building2, Gauge, History, type LucideIcon, UserRound, Users, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useTranslations } from 'use-intl'

import { AuditExplorer } from '@/components/audit/explorer'
import { OperationalData } from '@/components/intensity/operational-data'
import { ProfileCard } from '@/components/profile-settings'
import { OrganizationSettings } from '@/components/settings/organization'
import { SitesUsers } from '@/components/settings/sites-users'
import { Button } from '@/components/ui/button'
import { DialogOverlay, DialogPortal } from '@/components/ui/dialog'
import { canReadOrgAudit } from '@/lib/access'
import { useSession } from '@/lib/session'
import { type Section, sectionsFor, type SettingsPlace, useOpenSettings } from '@/lib/settings'
import { cn } from '@/lib/utils'

const ICONS: Record<Section, LucideIcon> = {
  profile: UserRound,
  organization: Building2,
  'operational-data': Gauge,
  'sites-users': Users,
  'activity-logs': History,
}

/** On a phone the list is one row that scrolls sideways; the chosen section can start outside it. */
const reveal = (row: HTMLButtonElement | null) =>
  row?.scrollIntoView({ block: 'nearest', inline: 'center' })

/** The window over the page it was opened from; closing goes back to that page's own entry. */
export function SettingsOverlay() {
  const place = useRouterState({ select: (state) => state.location.state.settings })
  const { history } = useRouter()
  const openSettings = useOpenSettings()
  // The last place stays drawn while the window fades out.
  const [shown, setShown] = useState(place)
  if (place && place !== shown) setShown(place)
  // Going back lands a moment later; a second close meanwhile would leave the page too.
  const closing = useRef(false)
  useEffect(() => {
    closing.current = false
  }, [place])
  if (!shown) return null
  return (
    <SettingsWindow
      open={place !== undefined}
      place={shown}
      onMove={(next) => openSettings(next, { replace: true })}
      onClose={() => {
        if (closing.current) return
        closing.current = true
        history.back()
      }}
    />
  )
}

/** Settings as one large window (ADR 0035): the person's own things and the organization's in a
 * list, the chosen one beside it. */
export function SettingsWindow({
  open = true,
  place,
  onMove,
  onClose,
}: {
  open?: boolean
  place: SettingsPlace
  onMove: (place: SettingsPlace) => void
  onClose: () => void
}) {
  const t = useTranslations('app')
  const ti = useTranslations('intensity.operationalData')
  const session = useSession()
  const sections = sectionsFor(session.user.role)
  const { section } = place
  const popup = useRef<HTMLDivElement>(null)

  const label = (name: Section) => {
    if (name === 'operational-data') return ti('tab')
    // Without the users list the section is only the sites (permissions.md, org users table).
    if (name === 'sites-users' && !canReadOrgAudit(session.user.role)) {
      return t('orgSettings.listOfSites')
    }
    return t(`orgSettings.tabs.${name}`)
  }

  const row = (name: Section) => {
    const Icon = ICONS[name]
    return (
      <button
        key={name}
        ref={name === section ? reveal : undefined}
        type="button"
        aria-current={name === section ? 'page' : undefined}
        onClick={() => name !== section && onMove({ section: name })}
        className="flex min-h-8 shrink-0 items-center gap-2 rounded-md px-2.5 text-left text-sm text-muted-foreground transition-colors outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50 aria-[current=page]:bg-accent aria-[current=page]:font-medium aria-[current=page]:text-accent-foreground md:w-full"
      >
        <Icon className="size-4 shrink-0" aria-hidden />
        <span className="truncate">{label(name)}</span>
      </button>
    )
  }

  return (
    <DialogPrimitive.Root
      open={open}
      onOpenChange={(next) => !next && onClose()}
      // A stray click beside the window would drop whatever is being edited in it.
      disablePointerDismissal
    >
      <DialogPortal>
        <DialogOverlay />
        <DialogPrimitive.Popup
          ref={popup}
          initialFocus={popup}
          data-slot="settings-window"
          className="fixed inset-0 z-50 flex flex-col overflow-hidden bg-background text-sm text-foreground duration-200 ease-out outline-none md:inset-auto md:top-1/2 md:left-1/2 md:h-[min(47rem,calc(100svh-3rem))] md:w-[min(74rem,calc(100%-3rem))] md:-translate-x-1/2 md:-translate-y-1/2 md:flex-row md:rounded-2xl md:ring-1 md:ring-foreground/10 data-open:animate-in data-open:fade-in-0 data-open:zoom-in-98 data-closed:animate-out data-closed:duration-160 data-closed:fade-out-0 data-closed:zoom-out-98"
        >
          <DialogPrimitive.Title className="sr-only">
            {t('orgSettings.title')}
          </DialogPrimitive.Title>
          <div className="shrink-0 border-b bg-sidebar pr-12 md:w-54 md:border-r md:border-b-0 md:pr-0">
            <nav
              aria-label={t('orgSettings.title')}
              className="flex gap-1 overflow-x-auto p-2 md:flex-col md:overflow-x-visible md:p-3"
            >
              <p className="hidden px-2.5 pt-1 pb-1.5 text-xs text-muted-foreground md:block">
                {t('orgSettings.you')}
              </p>
              {row('profile')}
              <p className="hidden truncate px-2.5 pt-4 pb-1.5 text-xs text-muted-foreground md:block">
                {session.org?.companyName}
              </p>
              {sections.filter((name) => name !== 'profile').map(row)}
            </nav>
          </div>
          <div
            // A section starts at its top, and its fields never mix with another's.
            key={section}
            className="min-w-0 flex-1 overflow-y-auto overscroll-contain px-4 py-5 [--sticky-top:0rem] md:px-6"
          >
            <h2 className="mb-5 pr-10 text-lg font-medium tracking-[-0.01em]">{label(section)}</h2>
            <div className={cn(section !== 'activity-logs' && 'max-w-4xl')}>
              {section === 'profile' && <ProfileCard />}
              {section === 'organization' && <OrganizationSettings />}
              {section === 'operational-data' && sections.includes(section) && <OperationalData />}
              {section === 'sites-users' && <SitesUsers />}
              {section === 'activity-logs' && sections.includes(section) && (
                <AuditExplorer
                  variant="org"
                  search={place.log ?? {}}
                  onSearch={(log) => onMove({ section, log })}
                />
              )}
            </div>
          </div>
          <DialogPrimitive.Close
            render={
              <Button
                variant="ghost"
                size="icon"
                aria-label={t('common.close')}
                className="absolute top-2 right-2 md:top-3 md:right-3"
              />
            }
          >
            <X />
          </DialogPrimitive.Close>
        </DialogPrimitive.Popup>
      </DialogPortal>
    </DialogPrimitive.Root>
  )
}

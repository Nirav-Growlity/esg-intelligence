import { Link, useRouterState } from '@tanstack/react-router'
import { ChevronDown, Eye, type LucideIcon, Search } from 'lucide-react'
import { Fragment, type ReactNode, useEffect, useState } from 'react'
import { useTranslations } from 'use-intl'

import type { SessionOut } from '@/api/generated/model'
import { AccountMenu, type AccountLink } from '@/components/account-menu'
import { CommandPalette, type PaletteExtras, type PaletteGroup } from '@/components/command-palette'
import { SwapIcon } from '@/components/swap-icon'
import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbLink,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from '@/components/ui/breadcrumb'
import { Button } from '@/components/ui/button'
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible'
import { Kbd } from '@/components/ui/kbd'
import { Separator } from '@/components/ui/separator'
import {
  Sidebar,
  SidebarContent,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarInset,
  SidebarMenu,
  SidebarMenuBadge,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarMenuSub,
  SidebarMenuSubItem,
  SidebarProvider,
  SidebarRail,
  SidebarTrigger,
  useSidebar,
} from '@/components/ui/sidebar'
import type { FeatureState } from '@/lib/access'
import { useStopLoginAs } from '@/lib/account-actions'
import { cn } from '@/lib/utils'

/** A sidebar link, a module with its pages (a group with an icon, ADR 0033), or a labelled group
 * of links ("More"). */
export interface NavItem {
  to: string
  label: string
  icon?: LucideIcon
  /** Beside the label (the Super Admin's waiting approvals); a dot stands in when collapsed. */
  badge?: ReactNode
  /** What the badge says, read as part of the link's name and shown in its tooltip. */
  badgeLabel?: string
  /** Other paths that belong to this section (the Reports page under GHG Report). */
  activeFor?: string[]
  /** False while a link in `below` is the page: the entry then lights up only when the sidebar
   * is collapsed and hides that link (ADR 0039). */
  current?: false
  /** Under the entry while the sidebar is open: the customer the admin panel has open. */
  below?: ReactNode
  items?: Omit<NavItem, 'items'>[]
}

/** A step above the page in the header; without `to` it is the page itself. */
export interface Crumb {
  label: string
  to?: string
  /** Its page opens with this page's search (the method and year of the factors). */
  keepSearch?: true
}

interface ShellProps {
  session: SessionOut
  nav: NavItem[]
  homeHref: string
  /** The account menu's pages: the profile, and the org's settings. */
  accountLinks: AccountLink[]
  showTheme: boolean
  /** The `translation` feature; the admin panel has no language choice. */
  language?: FeatureState
  /** Replaces the section name in the header where a page lies deeper than its section. */
  crumbs?: Crumb[]
  /** More to find with Ctrl K than the shell's own pages. */
  palette?: PaletteExtras
  /** Before the account menu (the notification bell). */
  headerActions?: ReactNode
  /** Under the page (the org's site footer). */
  footer?: ReactNode
  /** Beside the page (the assistant). */
  aside?: ReactNode
  children: ReactNode
}

// ADR 0023 G5: active items take the brand tint, hover stays neutral.
const ACTIVE = 'data-active:bg-accent data-active:text-accent-foreground data-active:font-medium'
const ACTIVE_COLLAPSED =
  'group-data-[collapsible=icon]:bg-accent group-data-[collapsible=icon]:text-accent-foreground'
// What only the open sidebar shows: gone before the edge reaches it, back once there is room.
const FADE =
  'transition-opacity delay-60 duration-200 group-data-[collapsible=icon]:opacity-0 group-data-[collapsible=icon]:delay-0 group-data-[collapsible=icon]:duration-120'

function readSidebarOpen() {
  try {
    return !document.cookie.split('; ').includes('sidebar_state=false')
  } catch {
    return true
  }
}

function isMac() {
  return /Mac|iPhone|iPad/.test(navigator.platform)
}

function isEditable(target: EventTarget | null) {
  return (
    target instanceof HTMLElement &&
    (target.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName))
  )
}

export function AppShell({
  session,
  nav,
  homeHref,
  accountLinks,
  showTheme,
  language,
  crumbs,
  palette,
  headerActions,
  footer,
  aside,
  children,
}: ShellProps) {
  const t = useTranslations('app.nav')
  const pathname = useRouterState({ select: (state) => state.location.pathname })
  const [paletteOpen, setPaletteOpen] = useState(false)

  // The profile page lives under /admin/user but belongs to no section.
  const accountPage = accountLinks.find((link) => link.to === pathname)
  const isActive = (to: string, also: string[] = []) =>
    !accountPage &&
    [to, ...also].some((path) => pathname === path || pathname.startsWith(`${path}/`))

  const links = nav.filter((item) => !item.items)
  const modules = nav.filter((item) => item.items && item.icon)
  const groups = nav.filter((item) => item.items && !item.icon)
  const flat: NavItem[] = nav.flatMap((item) => item.items ?? [item])
  const currentModule = modules.find((module) =>
    module.items?.some((page) => isActive(page.to, page.activeFor)),
  )?.to
  // One module open at a time: the one the page is in, until the person opens another. Held
  // here so it survives the sidebar collapsing and opening again.
  const [openModule, setOpenModule] = useState(currentModule ?? modules.at(0)?.to)
  const [lastModule, setLastModule] = useState(currentModule)
  if (currentModule !== lastModule) {
    setLastModule(currentModule)
    if (currentModule) setOpenModule(currentModule)
  }
  const section =
    flat.find((item) => isActive(item.to, item.activeFor))?.label ?? accountPage?.label

  const trail = crumbs ?? (section ? [{ label: section }] : [])

  const paletteGroups: PaletteGroup[] = [
    ...(palette?.groups ?? []),
    {
      value: t('goTo'),
      items: nav.flatMap((item) =>
        (item.items ?? [item]).map(({ to, label, icon }) => ({ to, label, icon })),
      ),
    },
    {
      value: t('account'),
      items: accountLinks,
    },
  ].filter((group) => group.items.length > 0)

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key.toLowerCase() !== 'k' || !(event.metaKey || event.ctrlKey)) return
      // Typing in a field, or another dialog open (a form), keeps the shortcut out of the way.
      const busy =
        isEditable(event.target) || document.querySelector('[role="dialog"], [role="alertdialog"]')
      if (busy && !paletteOpen) return
      event.preventDefault()
      setPaletteOpen((open) => !open)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [paletteOpen])

  return (
    <SidebarProvider defaultOpen={readSidebarOpen()}>
      <a
        href="#main"
        className="sr-only z-50 rounded-lg bg-card px-3 py-2 text-sm font-medium shadow-md focus-visible:not-sr-only focus-visible:fixed focus-visible:top-2 focus-visible:left-2 focus-visible:ring-3 focus-visible:ring-ring/50"
      >
        {t('skipToContent')}
      </a>
      <Sidebar collapsible="icon" variant="inset" title={t('label')}>
        <SidebarHeader>
          <Brand href={homeHref} />
        </SidebarHeader>
        <SidebarContent role="navigation" aria-label={t('label')}>
          {modules.map((module) => (
            <SidebarGroup key={module.to}>
              <SidebarGroupContent>
                <NavModule
                  module={module}
                  isActive={isActive}
                  current={module.to === currentModule}
                  open={module.to === openModule}
                  onOpenChange={(open) => setOpenModule(open ? module.to : undefined)}
                />
              </SidebarGroupContent>
            </SidebarGroup>
          ))}
          {links.length > 0 && (
            <SidebarGroup>
              <SidebarGroupContent>
                <NavLinks items={links} isActive={isActive} />
              </SidebarGroupContent>
            </SidebarGroup>
          )}
          {groups.map((group) => (
            <SidebarGroup key={group.label}>
              <SidebarGroupLabel>{group.label}</SidebarGroupLabel>
              <SidebarGroupContent>
                <NavLinks items={group.items ?? []} isActive={isActive} />
              </SidebarGroupContent>
            </SidebarGroup>
          ))}
        </SidebarContent>
        <SidebarRail aria-label={t('toggleSidebar')} title={t('toggleSidebar')} />
      </Sidebar>
      <SidebarInset id="main" tabIndex={-1} className="min-w-0 outline-none">
        <header className="sticky top-0 z-20 flex h-13 shrink-0 items-center gap-2 border-b bg-background/90 px-3 backdrop-blur-sm md:rounded-t-xl md:px-4">
          <SidebarTrigger aria-label={t('toggleSidebar')} className="-ml-1 text-muted-foreground" />
          <Separator
            orientation="vertical"
            className="mr-1 data-vertical:h-4 data-vertical:self-center"
          />
          <Breadcrumb className="min-w-0">
            <BreadcrumbList className="flex-nowrap">
              {session.org?.companyName && (
                <>
                  <BreadcrumbItem className="hidden min-w-0 sm:inline-flex">
                    <span className="truncate">{session.org.companyName}</span>
                  </BreadcrumbItem>
                  {trail.length > 0 && <BreadcrumbSeparator className="hidden sm:block" />}
                </>
              )}
              {trail.map(({ label, to, keepSearch }) =>
                to ? (
                  <Fragment key={to}>
                    <BreadcrumbItem className="hidden min-w-0 sm:inline-flex">
                      <BreadcrumbLink
                        className="truncate rounded-sm outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
                        render={<Link to={to} search={keepSearch} />}
                      >
                        {label}
                      </BreadcrumbLink>
                    </BreadcrumbItem>
                    <BreadcrumbSeparator className="hidden sm:block" />
                  </Fragment>
                ) : (
                  <BreadcrumbItem key={label} className="min-w-0">
                    <BreadcrumbPage className="truncate font-medium">{label}</BreadcrumbPage>
                  </BreadcrumbItem>
                ),
              )}
            </BreadcrumbList>
          </Breadcrumb>
          <div className="ml-auto flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => setPaletteOpen(true)}
              aria-label={t('search')}
              aria-keyshortcuts="Control+K Meta+K"
              className="flex h-8 items-center gap-2 rounded-lg bg-muted px-2.5 text-sm text-muted-foreground transition-colors outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50 md:w-64"
            >
              <Search className="size-4 shrink-0" aria-hidden />
              <span className="hidden truncate md:inline">{t('search')}</span>
              <Kbd className="ml-auto hidden md:inline-flex">
                {t('searchShortcut', { mac: String(isMac()) })}
              </Kbd>
            </button>
            {headerActions}
            <AccountMenu
              session={session}
              links={accountLinks}
              theme={showTheme}
              language={language}
            />
          </div>
        </header>
        {/* A page with its own bottom bar becomes a column, so the bar reaches the bottom of a
            short page too. */}
        <div className="w-full flex-1 px-4 py-6 has-data-page-bar:flex has-data-page-bar:flex-col md:px-6 lg:px-8">
          {children}
        </div>
        {footer}
      </SidebarInset>
      {aside}
      <CommandPalette
        open={paletteOpen}
        onOpenChange={setPaletteOpen}
        groups={paletteGroups}
        extras={palette}
      />
      {session.impersonation && session.org && (
        <ImpersonationBadge name={session.org.companyName || session.user.name} />
      )}
    </SidebarProvider>
  )
}

function Brand({ href }: { href: string }) {
  return (
    <Link
      to={href}
      className="relative flex h-10 shrink-0 items-center overflow-hidden rounded-md px-2 outline-none focus-visible:ring-2 focus-visible:ring-sidebar-ring"
    >
      <img
        src="/growlity-logo.svg"
        alt="Growlity"
        width={94}
        height={28}
        className={cn('h-7 w-auto max-w-none', FADE)}
      />
      <img
        src="/growlity-g.svg"
        alt=""
        width={24}
        height={24}
        className="absolute left-1 size-6 opacity-0 transition-opacity duration-200 group-data-[collapsible=icon]:opacity-100"
      />
    </Link>
  )
}

function NavLinks({
  items,
  isActive,
}: {
  items: NavItem[]
  isActive: (to: string, also?: string[]) => boolean
}) {
  const { isMobile, setOpenMobile } = useSidebar()
  return (
    <SidebarMenu>
      {items.map((item) => {
        const Icon = item.icon
        const within = isActive(item.to, item.activeFor)
        const active = item.current ?? within
        return (
          <SidebarMenuItem key={item.to}>
            <SidebarMenuButton
              isActive={active}
              aria-current={active ? 'page' : undefined}
              tooltip={item.badgeLabel ? `${item.label} · ${item.badgeLabel}` : item.label}
              className={cn('relative', ACTIVE, within && !active && ACTIVE_COLLAPSED)}
              render={<Link to={item.to} onClick={() => isMobile && setOpenMobile(false)} />}
            >
              {Icon && <Icon aria-hidden />}
              <span className={FADE}>{item.label}</span>
              {item.badgeLabel && <span className="sr-only">, {item.badgeLabel}</span>}
              {item.badge && (
                <span
                  aria-hidden
                  className="absolute top-1 right-1 hidden size-2 rounded-full bg-primary ring-2 ring-sidebar group-data-[collapsible=icon]:block"
                />
              )}
            </SidebarMenuButton>
            {item.badge && (
              <SidebarMenuBadge aria-hidden={item.badgeLabel ? true : undefined}>
                {item.badge}
              </SidebarMenuBadge>
            )}
            {item.below}
          </SidebarMenuItem>
        )
      })}
    </SidebarMenu>
  )
}

/** A module and its pages. The one the page is in wears the brand colour, and the tint too while
 * it is folded and hides the page's own row. Collapsed to icons, the same rows stay in the same
 * places and only their labels go (ADR 0033). */
function NavModule({
  module,
  isActive,
  current,
  open,
  onOpenChange,
}: {
  module: NavItem
  isActive: (to: string, also?: string[]) => boolean
  current: boolean
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const { isMobile, setOpenMobile } = useSidebar()
  const Icon = module.icon
  return (
    <SidebarMenu>
      <Collapsible open={open} onOpenChange={onOpenChange} render={<SidebarMenuItem />}>
        <CollapsibleTrigger
          render={
            <SidebarMenuButton
              tooltip={module.label}
              isActive={current && !open}
              className={cn('font-medium', ACTIVE, current && 'text-accent-foreground')}
            />
          }
        >
          {Icon && <Icon aria-hidden />}
          <span className={cn('truncate', FADE)}>{module.label}</span>
          <span className={cn('ml-auto', FADE)}>
            <ChevronDown
              aria-hidden
              className="text-muted-foreground transition-transform duration-200 group-data-panel-open/menu-button:rotate-180"
            />
          </span>
        </CollapsibleTrigger>
        {/* The side padding leaves room for the focus ring, which the clipping would cut. */}
        <CollapsibleContent className="-mx-2 h-(--collapsible-panel-height) overflow-hidden px-2 transition-[height,opacity] duration-240 ease-drawer data-ending-style:h-0 data-ending-style:opacity-0 data-ending-style:duration-200 data-starting-style:h-0 data-starting-style:opacity-0">
          <SidebarMenuSub className="mt-1 transition-[margin,padding,border-color,translate] duration-300 ease-drawer group-data-[collapsible=icon]:mx-0 group-data-[collapsible=icon]:flex group-data-[collapsible=icon]:translate-x-0 group-data-[collapsible=icon]:border-transparent group-data-[collapsible=icon]:px-0 group-data-[collapsible=icon]:duration-240">
            {(module.items ?? []).map((page) => {
              const PageIcon = page.icon
              const active = isActive(page.to, page.activeFor)
              return (
                <SidebarMenuSubItem key={page.to}>
                  <SidebarMenuButton
                    isActive={active}
                    aria-current={active ? 'page' : undefined}
                    tooltip={page.label}
                    className={cn('-translate-x-px', ACTIVE)}
                    render={<Link to={page.to} onClick={() => isMobile && setOpenMobile(false)} />}
                  >
                    {PageIcon && <PageIcon aria-hidden />}
                    <span className={FADE}>{page.label}</span>
                  </SidebarMenuButton>
                </SidebarMenuSubItem>
              )
            })}
          </SidebarMenuSub>
        </CollapsibleContent>
      </Collapsible>
    </SidebarMenu>
  )
}

const BADGE_KEY = 'impersonate_badge_collapsed'
// Ghost buttons sit on the inverted (foreground-coloured) badge, so their colours flip too.
const BADGE_ICON_BUTTON =
  'rounded-full text-background hover:bg-background/15 hover:text-background focus-visible:ring-primary dark:hover:bg-background/15'

function readCollapsed() {
  try {
    return sessionStorage.getItem(BADGE_KEY) === '1'
  } catch {
    return false
  }
}

/** Shown on every page while a staff member is logged in as an org (accounts.md). */
function ImpersonationBadge({ name }: { name: string }) {
  const t = useTranslations('app.impersonation')
  const stopLoginAs = useStopLoginAs()
  const [collapsed, setCollapsed] = useState(readCollapsed)
  const toggle = (value: boolean) => {
    setCollapsed(value)
    try {
      sessionStorage.setItem(BADGE_KEY, value ? '1' : '0')
    } catch {
      // Storage may be blocked; the badge still works for this page.
    }
  }
  return (
    <div
      role="status"
      className={cn(
        'fixed bottom-4 left-1/2 z-40 flex -translate-x-1/2 items-center gap-1 rounded-full bg-foreground py-1 text-sm text-background shadow-lg shadow-blue-950/30',
        collapsed ? 'px-1' : 'pr-1 pl-3',
      )}
    >
      {!collapsed && (
        <>
          <Eye className="size-4 shrink-0 text-primary" aria-hidden />
          <span className="max-w-[40vw] truncate px-1 font-medium">{t('viewing', { name })}</span>
          <Button
            onClick={() => void stopLoginAs('/admin')}
            className="rounded-full focus-visible:ring-background/60"
          >
            {t('exit')}
          </Button>
        </>
      )}
      {/* One button in both states, so its icon crossfades and focus stays on it. */}
      <Button
        variant="ghost"
        size="icon"
        onClick={() => toggle(!collapsed)}
        aria-label={collapsed ? t('expand') : t('collapse')}
        className={BADGE_ICON_BUTTON}
      >
        <SwapIcon showOn={collapsed} on={<Eye aria-hidden />} off={<ChevronDown aria-hidden />} />
      </Button>
    </div>
  )
}

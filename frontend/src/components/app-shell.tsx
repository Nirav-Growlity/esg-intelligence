import { Link, useRouterState } from '@tanstack/react-router'
import {
  ChevronDown,
  ChevronsUpDown,
  Eye,
  LogOut,
  type LucideIcon,
  Search,
  UserRound,
} from 'lucide-react'
import { type ReactNode, useEffect, useState } from 'react'
import { useTranslations } from 'use-intl'

import type { SessionOut } from '@/api/generated/model'
import { CommandPalette, type PaletteGroup } from '@/components/command-palette'
import { ThemeToggle } from '@/components/theme-toggle'
import { Avatar, AvatarFallback } from '@/components/ui/avatar'
import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from '@/components/ui/breadcrumb'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { Kbd } from '@/components/ui/kbd'
import { Separator } from '@/components/ui/separator'
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarInset,
  SidebarMenu,
  SidebarMenuBadge,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarProvider,
  SidebarRail,
  SidebarTrigger,
  useSidebar,
} from '@/components/ui/sidebar'
import { useSignOut, useStopLoginAs } from '@/lib/account-actions'
import { cn } from '@/lib/utils'

/** A sidebar link, or a group of links ("More"), in the order and with the gates of today's header. */
export interface NavItem {
  to: string
  label: string
  icon?: LucideIcon
  /** Beside the label (the Super Admin's waiting approvals); a dot stands in when collapsed. */
  badge?: ReactNode
  /** What the badge says, read as part of the link's name and shown in its tooltip. */
  badgeLabel?: string
  /** Other paths that belong to this section (the GHG report under Reports). */
  activeFor?: string[]
  items?: { to: string; label: string; icon?: LucideIcon }[]
}

interface ShellProps {
  session: SessionOut
  nav: NavItem[]
  homeHref: string
  profileHref: string
  showThemeToggle: boolean
  /** Links above the user menu (the org's settings). */
  footerNav?: NavItem[]
  /** Beside the theme switch (the notification bell). */
  headerActions?: ReactNode
  children: ReactNode
}

// ADR 0023 G5: active items take the brand tint, hover stays neutral.
const ACTIVE = 'data-active:bg-accent data-active:text-accent-foreground data-active:font-medium'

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
  profileHref,
  showThemeToggle,
  footerNav = [],
  headerActions,
  children,
}: ShellProps) {
  const t = useTranslations('app.nav')
  const tu = useTranslations('app.userMenu')
  const pathname = useRouterState({ select: (state) => state.location.pathname })
  const [paletteOpen, setPaletteOpen] = useState(false)

  // The profile page lives under /admin/user but belongs to no section.
  const isActive = (to: string, also: string[] = []) =>
    pathname !== profileHref &&
    [to, ...also].some((path) => pathname === path || pathname.startsWith(`${path}/`))

  const links = nav.filter((item) => !item.items)
  const groups = nav.filter((item) => item.items)
  const flat: NavItem[] = [...nav.flatMap((item) => item.items ?? [item]), ...footerNav]
  const section =
    flat.find((item) => isActive(item.to, item.activeFor))?.label ??
    (pathname === profileHref ? tu('profile') : undefined)

  const paletteGroups: PaletteGroup[] = [
    {
      value: t('goTo'),
      items: nav.flatMap((item) =>
        (item.items ?? [item]).map(({ to, label, icon }) => ({ to, label, icon })),
      ),
    },
    {
      value: t('account'),
      items: [
        ...footerNav.map(({ to, label, icon }) => ({ to, label, icon })),
        { to: profileHref, label: tu('profile'), icon: UserRound },
      ],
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
        <SidebarFooter>
          {footerNav.length > 0 && <NavLinks items={footerNav} isActive={isActive} />}
          <UserMenu session={session} profileHref={profileHref} />
        </SidebarFooter>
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
                  {section && <BreadcrumbSeparator className="hidden sm:block" />}
                </>
              )}
              {section && (
                <BreadcrumbItem className="min-w-0">
                  <BreadcrumbPage className="truncate font-medium">{section}</BreadcrumbPage>
                </BreadcrumbItem>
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
            {showThemeToggle && <ThemeToggle />}
          </div>
        </header>
        <div className="w-full flex-1 px-4 py-6 md:px-6 lg:px-8">{children}</div>
      </SidebarInset>
      <CommandPalette open={paletteOpen} onOpenChange={setPaletteOpen} groups={paletteGroups} />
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
      className="flex h-10 shrink-0 items-center rounded-md px-2 outline-none group-data-[collapsible=icon]:invisible focus-visible:ring-2 focus-visible:ring-sidebar-ring"
    >
      <img
        src="/growlity-logo.svg"
        alt="Growlity"
        width={94}
        height={28}
        className="h-7 w-auto dark:hidden"
      />
      <img
        src="/growlity-logo-white.svg"
        alt="Growlity"
        width={94}
        height={28}
        className="hidden h-7 w-auto dark:block"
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
        const active = isActive(item.to, item.activeFor)
        return (
          <SidebarMenuItem key={item.to}>
            <SidebarMenuButton
              isActive={active}
              aria-current={active ? 'page' : undefined}
              tooltip={item.badgeLabel ? `${item.label} · ${item.badgeLabel}` : item.label}
              className={cn('relative', ACTIVE)}
              render={<Link to={item.to} onClick={() => isMobile && setOpenMobile(false)} />}
            >
              {Icon && <Icon aria-hidden />}
              <span>{item.label}</span>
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
          </SidebarMenuItem>
        )
      })}
    </SidebarMenu>
  )
}

function initials(name: string) {
  const parts = name.trim().split(/\s+/)
  return ((parts[0]?.[0] ?? '') + (parts.length > 1 ? (parts.at(-1)?.[0] ?? '') : '')).toUpperCase()
}

function UserMenu({ session, profileHref }: { session: SessionOut; profileHref: string }) {
  const t = useTranslations('app.userMenu')
  const signOut = useSignOut()
  const stopLoginAs = useStopLoginAs()
  const { isMobile } = useSidebar()
  const { user } = session
  return (
    <SidebarMenu>
      <SidebarMenuItem>
        <DropdownMenu>
          <DropdownMenuTrigger
            aria-label={t('open')}
            render={
              <SidebarMenuButton
                size="lg"
                className="data-popup-open:bg-sidebar-accent data-popup-open:text-sidebar-accent-foreground"
              />
            }
          >
            <Avatar className="size-8 rounded-lg">
              <AvatarFallback className="rounded-lg bg-accent text-xs font-semibold text-accent-foreground">
                {initials(user.name || user.email) || <UserRound className="size-4" />}
              </AvatarFallback>
            </Avatar>
            <span className="grid min-w-0 flex-1 text-left leading-tight">
              <span className="truncate text-sm font-medium text-sidebar-accent-foreground">
                {user.name}
              </span>
              <span className="truncate text-xs">{user.email}</span>
            </span>
            <ChevronsUpDown className="ml-auto size-4" aria-hidden />
          </DropdownMenuTrigger>
          <DropdownMenuContent
            side={isMobile ? 'top' : 'right'}
            align="end"
            sideOffset={8}
            className="w-60"
          >
            <DropdownMenuGroup>
              <DropdownMenuLabel className="grid gap-0.5">
                <span className="truncate text-sm font-medium text-foreground">{user.name}</span>
                <span className="truncate font-normal">{user.email}</span>
              </DropdownMenuLabel>
            </DropdownMenuGroup>
            <DropdownMenuSeparator />
            <DropdownMenuItem render={<Link to={profileHref} />}>
              <UserRound />
              {t('profile')}
            </DropdownMenuItem>
            <DropdownMenuSeparator />
            {session.impersonation ? (
              <DropdownMenuItem onClick={() => void stopLoginAs('/')}>
                <LogOut />
                {t('stopImpersonating')}
              </DropdownMenuItem>
            ) : (
              <DropdownMenuItem onClick={() => void signOut()}>
                <LogOut />
                {t('signOut')}
              </DropdownMenuItem>
            )}
          </DropdownMenuContent>
        </DropdownMenu>
      </SidebarMenuItem>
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
        'fixed bottom-4 left-1/2 z-40 flex -translate-x-1/2 items-center gap-1 rounded-full bg-foreground py-1 text-sm text-background shadow-[0_8px_24px_-6px_rgb(0_0_0/0.35)]',
        collapsed ? 'px-1' : 'pr-1 pl-3',
      )}
    >
      {collapsed ? (
        <Button
          variant="ghost"
          size="icon"
          onClick={() => toggle(false)}
          aria-label={t('expand')}
          className={BADGE_ICON_BUTTON}
        >
          <Eye aria-hidden />
        </Button>
      ) : (
        <>
          <Eye className="size-4 shrink-0 text-primary" aria-hidden />
          <span className="max-w-[40vw] truncate px-1 font-medium">{t('viewing', { name })}</span>
          <Button
            onClick={() => void stopLoginAs('/admin')}
            className="rounded-full focus-visible:ring-background/60"
          >
            {t('exit')}
          </Button>
          <Button
            variant="ghost"
            size="icon"
            onClick={() => toggle(true)}
            aria-label={t('collapse')}
            className={BADGE_ICON_BUTTON}
          >
            <ChevronDown aria-hidden />
          </Button>
        </>
      )}
    </div>
  )
}

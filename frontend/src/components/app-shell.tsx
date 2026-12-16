import { Link, useRouterState } from '@tanstack/react-router'
import { ChevronDown, Eye, LogOut, Menu, UserRound } from 'lucide-react'
import { type ReactNode, useState } from 'react'
import { useTranslations } from 'use-intl'

import type { SessionOut } from '@/api/generated/model'
import { ThemeToggle } from '@/components/theme-toggle'
import { Avatar, AvatarFallback } from '@/components/ui/avatar'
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
import {
  NavigationMenu,
  NavigationMenuContent,
  NavigationMenuItem,
  NavigationMenuLink,
  NavigationMenuList,
  NavigationMenuTrigger,
} from '@/components/ui/navigation-menu'
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from '@/components/ui/sheet'
import { useSignOut, useStopLoginAs } from '@/lib/account-actions'
import { cn } from '@/lib/utils'

/** A top-bar link, or a menu of links ("More"), as the current app's header has. */
export interface NavItem {
  to: string
  label: string
  /** A count beside the label (the Super Admin's waiting approvals). */
  badge?: ReactNode
  /** Other paths that belong to this section (the GHG report under Reports). */
  activeFor?: string[]
  items?: { to: string; label: string }[]
}

interface ShellProps {
  session: SessionOut
  nav: NavItem[]
  homeHref: string
  profileHref: string
  showThemeToggle: boolean
  /** Extra controls left of the user menu (the org's settings button). */
  actions?: ReactNode
  children: ReactNode
}

export function AppShell({
  session,
  nav,
  homeHref,
  profileHref,
  showThemeToggle,
  actions,
  children,
}: ShellProps) {
  const t = useTranslations('app.nav')
  const [menuOpen, setMenuOpen] = useState(false)
  return (
    <div className="flex min-h-svh flex-col bg-background">
      <a
        href="#main"
        className="sr-only z-50 rounded-lg bg-card px-3 py-2 text-sm font-medium shadow-md focus-visible:not-sr-only focus-visible:fixed focus-visible:top-2 focus-visible:left-2 focus-visible:ring-3 focus-visible:ring-ring/50"
      >
        {t('skipToContent')}
      </a>
      <header className="sticky top-0 z-30 border-b bg-card/95 backdrop-blur-sm">
        <div className="flex h-14 w-full items-center gap-2 px-4 md:gap-8 md:px-6 lg:px-8">
          {nav.length > 0 && (
            <Sheet open={menuOpen} onOpenChange={setMenuOpen}>
              <SheetTrigger
                render={<Button variant="ghost" size="icon" className="-ml-2 md:hidden" />}
                aria-label={t('openMenu')}
              >
                <Menu />
              </SheetTrigger>
              <SheetContent side="left" className="w-72 gap-0 p-0">
                <SheetTitle className="sr-only">{t('label')}</SheetTitle>
                <Brand href={homeHref} className="px-5" />
                <MobileNav items={nav} onNavigate={() => setMenuOpen(false)} />
              </SheetContent>
            </Sheet>
          )}
          <Brand href={homeHref} />
          <TopNav items={nav} profileHref={profileHref} />
          <div className="ml-auto flex items-center gap-1.5">
            {showThemeToggle && <ThemeToggle />}
            {actions}
            <UserMenu session={session} profileHref={profileHref} />
          </div>
        </div>
      </header>
      <main
        id="main"
        tabIndex={-1}
        className="w-full flex-1 px-4 py-6 outline-none md:px-6 lg:px-8"
      >
        {children}
      </main>
      {session.impersonation && session.org && (
        <ImpersonationBadge name={session.org.companyName || session.user.name} />
      )}
    </div>
  )
}

function Brand({ href, className }: { href: string; className?: string }) {
  return (
    <Link to={href} className={cn('flex h-14 shrink-0 items-center', className)}>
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

// Registry navigation-menu, restyled as flat header links: no pill backgrounds, the current
// section marked by colour and a bar on the header's bottom edge.
const TOP_LINK =
  'relative h-14 gap-1 rounded-none bg-transparent px-0 py-0 text-sm font-medium whitespace-nowrap text-muted-foreground transition-colors hover:bg-transparent hover:text-foreground focus:bg-transparent focus-visible:text-foreground focus-visible:underline focus-visible:ring-0 focus-visible:outline-none data-active:bg-transparent data-active:hover:bg-transparent data-active:focus:bg-transparent data-open:bg-transparent data-open:text-foreground data-popup-open:bg-transparent data-popup-open:text-foreground data-open:hover:bg-transparent data-popup-open:hover:bg-transparent data-open:focus:bg-transparent'
const TOP_ACTIVE =
  'text-primary hover:text-primary after:absolute after:inset-x-0 after:-bottom-px after:h-0.5 after:rounded-full after:bg-primary'

function TopNav({ items, profileHref }: { items: NavItem[]; profileHref: string }) {
  const t = useTranslations('app.nav')
  const pathname = useRouterState({ select: (state) => state.location.pathname })
  // The profile page lives under /admin/user but belongs to no section.
  const isActive = (to: string, also: string[] = []) =>
    pathname !== profileHref &&
    [to, ...also].some((path) => pathname === path || pathname.startsWith(`${path}/`))
  if (!items.length) return null
  return (
    <NavigationMenu aria-label={t('label')} className="hidden flex-none md:flex">
      <NavigationMenuList className="gap-6">
        {items.map((item) =>
          item.items ? (
            <NavigationMenuItem key={item.label}>
              <NavigationMenuTrigger
                className={cn(TOP_LINK, item.items.some((sub) => isActive(sub.to)) && TOP_ACTIVE)}
              >
                {item.label}
              </NavigationMenuTrigger>
              <NavigationMenuContent>
                <ul className="grid min-w-48 gap-0.5">
                  {item.items.map((sub) => (
                    <li key={sub.to}>
                      <NavigationMenuLink
                        active={isActive(sub.to)}
                        render={<Link to={sub.to} />}
                        className="data-active:text-primary"
                      >
                        {sub.label}
                      </NavigationMenuLink>
                    </li>
                  ))}
                </ul>
              </NavigationMenuContent>
            </NavigationMenuItem>
          ) : (
            <NavigationMenuItem key={item.to}>
              <NavigationMenuLink
                active={isActive(item.to, item.activeFor)}
                render={<Link to={item.to} />}
                className={cn(TOP_LINK, isActive(item.to, item.activeFor) && TOP_ACTIVE)}
              >
                {item.label}
                {item.badge}
              </NavigationMenuLink>
            </NavigationMenuItem>
          ),
        )}
      </NavigationMenuList>
    </NavigationMenu>
  )
}

function MobileNav({ items, onNavigate }: { items: NavItem[]; onNavigate: () => void }) {
  const t = useTranslations('app.nav')
  const links: { to: string; label: string; badge?: ReactNode }[] = items.flatMap(
    (item) => item.items ?? [item],
  )
  return (
    <nav aria-label={t('label')} className="grid gap-0.5 px-3 py-2">
      {links.map(({ to, label, badge }) => (
        <Link
          key={to}
          to={to}
          onClick={onNavigate}
          className="flex h-10 items-center rounded-[10px] px-3 text-sm text-foreground/80 transition-colors outline-none hover:bg-muted hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50 data-[status=active]:bg-accent data-[status=active]:font-medium data-[status=active]:text-accent-foreground"
        >
          {label}
          {badge && <span className="ml-auto">{badge}</span>}
        </Link>
      ))}
    </nav>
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
  const { user } = session
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        aria-label={t('open')}
        className="flex h-9 items-center gap-2 rounded-full pr-2 pl-1 text-sm outline-none hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50 aria-expanded:bg-muted"
      >
        <Avatar className="size-7">
          <AvatarFallback className="bg-accent text-xs font-semibold text-accent-foreground">
            {initials(user.name || user.email) || <UserRound className="size-4" />}
          </AvatarFallback>
        </Avatar>
        <span className="hidden max-w-40 truncate font-medium sm:block">{user.name}</span>
        <ChevronDown className="size-4 text-muted-foreground" aria-hidden />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-60">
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

import { Link } from '@tanstack/react-router'
import {
  ChevronLeft,
  ChevronRight,
  Languages,
  Lock,
  LogOut,
  type LucideIcon,
  Monitor,
  Moon,
  Sun,
} from 'lucide-react'
import { type ReactNode, useState } from 'react'
import { toast } from 'sonner'
import { useLocale, useTranslations } from 'use-intl'

import type { SessionOut } from '@/api/generated/model'
import { LanguageList } from '@/components/language-picker'
import { PersonAvatar } from '@/components/person-avatar'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import type { FeatureState } from '@/lib/access'
import { useSignOut, useStopLoginAs } from '@/lib/account-actions'
import { LANGUAGES } from '@/lib/locale'
import { type ThemeChoice, useTheme } from '@/lib/theme'

/** A row of the account menu: a page (`to`), or something that opens over the current one. */
export interface AccountLink {
  label: string
  icon: LucideIcon
  to?: string
  onOpen?: () => void
}

const THEMES: [ThemeChoice, LucideIcon][] = [
  ['light', Sun],
  ['dark', Moon],
  ['system', Monitor],
]

const ROW =
  'flex min-h-8 w-full items-center gap-2 rounded-md px-2 text-left text-sm outline-none hover:bg-accent hover:text-accent-foreground focus-visible:bg-accent focus-visible:text-accent-foreground [&_svg]:size-4 [&_svg]:shrink-0'

/** The header's account menu (ADR 0035): theme and language in place, the account's pages, and
 * the way out. */
export function AccountMenu({
  session,
  links,
  theme,
  language = 'hidden',
}: {
  session: SessionOut
  links: AccountLink[]
  /** Whether the theme can be changed here (the `theme_switch` feature). */
  theme: boolean
  /** The `translation` feature: hidden hides the row, locked shows it with a lock. */
  language?: FeatureState
}) {
  const t = useTranslations('app')
  const locale = useLocale()
  const signOut = useSignOut()
  const stopLoginAs = useStopLoginAs()
  const [open, setOpen] = useState(false)
  const [picking, setPicking] = useState(false)
  const { user } = session
  const close = () => setOpen(false)

  return (
    <Popover
      open={open}
      onOpenChange={(next) => {
        setOpen(next)
        if (next) setPicking(false)
      }}
    >
      <PopoverTrigger
        aria-label={t('userMenu.open')}
        className="rounded-full outline-none focus-visible:ring-3 focus-visible:ring-ring/50 data-popup-open:ring-3 data-popup-open:ring-ring/50"
      >
        <PersonAvatar name={user.name || user.email} />
      </PopoverTrigger>
      <PopoverContent align="end" className="w-72 gap-0 overflow-hidden p-0">
        {picking ? (
          <>
            <div className="border-b p-1">
              <button
                type="button"
                className={`${ROW} font-medium`}
                onClick={() => setPicking(false)}
              >
                <ChevronLeft aria-hidden />
                {t('language.label')}
              </button>
            </div>
            <LanguageList onPicked={close} />
          </>
        ) : (
          <>
            <div className="flex items-center gap-2.5 p-3">
              <PersonAvatar name={user.name || user.email} />
              <div className="grid min-w-0 leading-tight">
                <span className="truncate text-sm font-medium">{user.name}</span>
                <span className="truncate text-xs text-muted-foreground">{user.email}</span>
              </div>
            </div>
            {(theme || language !== 'hidden') && (
              <Group>
                {theme && <ThemeSwitch />}
                {language !== 'hidden' && (
                  <button
                    type="button"
                    className={ROW}
                    onClick={() =>
                      language === 'locked' ? toast.info(t('language.locked')) : setPicking(true)
                    }
                  >
                    <Languages aria-hidden />
                    <span className="flex-1">{t('language.label')}</span>
                    <span className="truncate text-muted-foreground">
                      {LANGUAGES.find((l) => l.code === locale)?.nativeName}
                    </span>
                    {language === 'locked' ? <Lock aria-hidden /> : <ChevronRight aria-hidden />}
                  </button>
                )}
              </Group>
            )}
            <Group>
              {links.map(({ label, icon: Icon, to, onOpen }) =>
                to ? (
                  <Link key={label} to={to} className={ROW} onClick={close}>
                    <Icon aria-hidden />
                    {label}
                  </Link>
                ) : (
                  <button
                    key={label}
                    type="button"
                    className={ROW}
                    onClick={() => {
                      close()
                      onOpen?.()
                    }}
                  >
                    <Icon aria-hidden />
                    {label}
                  </button>
                ),
              )}
            </Group>
            <Group>
              <button
                type="button"
                className={ROW}
                onClick={() => void (session.impersonation ? stopLoginAs('/') : signOut())}
              >
                <LogOut aria-hidden />
                {session.impersonation ? t('userMenu.stopImpersonating') : t('userMenu.signOut')}
              </button>
            </Group>
          </>
        )}
      </PopoverContent>
    </Popover>
  )
}

function Group({ children }: { children: ReactNode }) {
  return <div className="grid gap-0.5 border-t p-1">{children}</div>
}

function ThemeSwitch() {
  const t = useTranslations('app.theme')
  const { choice, setChoice } = useTheme()
  return (
    <ToggleGroup
      aria-label={t('label')}
      spacing={0}
      value={[choice]}
      // Pressing the chosen one again would clear the group; a theme stays chosen instead.
      onValueChange={(next) => {
        const theme = THEMES.find(([name]) => name === next[0])
        if (theme) setChoice(theme[0])
      }}
      className="m-1 w-auto"
    >
      {THEMES.map(([name, Icon]) => (
        <ToggleGroupItem key={name} value={name} className="flex-1 gap-1.5">
          <Icon aria-hidden />
          {t(name)}
        </ToggleGroupItem>
      ))}
    </ToggleGroup>
  )
}

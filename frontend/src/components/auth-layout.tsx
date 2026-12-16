import type { ReactNode } from 'react'
import { useTranslations } from 'use-intl'

const DEMO_URL = 'https://growlity.com/esg-intelligence'

/** Sign-in, reset and invitation pages: the brand panel on wide screens, the form beside it. */
export function AuthLayout({
  title,
  children,
  footer = true,
}: {
  title: string
  children: ReactNode
  footer?: boolean
}) {
  const t = useTranslations('auth.login')
  return (
    <div className="grid min-h-svh bg-background lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
      <aside className="relative hidden overflow-hidden bg-primary text-primary-foreground lg:flex lg:flex-col lg:justify-between lg:p-12">
        <img
          src="/growlity-logo-white.svg"
          alt="Growlity"
          width={121}
          height={36}
          className="h-9 w-fit"
        />
        <p className="max-w-md text-4xl leading-[1.1] font-semibold tracking-[-0.025em] text-balance">
          {t('tagline')}
        </p>
        {/* Scope rings: the three emission scopes, drawn as concentric arcs. */}
        <svg
          aria-hidden
          viewBox="0 0 400 400"
          className="pointer-events-none absolute -right-28 -bottom-28 size-[26rem] text-white/15"
          fill="none"
          stroke="currentColor"
        >
          <circle cx="200" cy="200" r="190" strokeWidth="2" />
          <circle cx="200" cy="200" r="135" strokeWidth="2" />
          <circle cx="200" cy="200" r="80" strokeWidth="2" />
        </svg>
      </aside>
      <main className="flex flex-col px-4 py-8 sm:px-8">
        <img
          src="/growlity-logo.svg"
          alt="Growlity"
          width={108}
          height={32}
          className="h-8 w-fit lg:hidden dark:hidden"
        />
        <img
          src="/growlity-logo-white.svg"
          alt="Growlity"
          width={108}
          height={32}
          className="hidden h-8 w-fit dark:block lg:dark:hidden"
        />
        <div className="mx-auto flex w-full max-w-sm flex-1 flex-col justify-center gap-6 py-10">
          <h1 className="text-2xl font-semibold tracking-[-0.02em]">{title}</h1>
          {children}
        </div>
        {footer && (
          <p className="text-center text-sm text-muted-foreground">
            {t('newToPlatform')}{' '}
            <a
              href={DEMO_URL}
              target="_blank"
              rel="noreferrer"
              className="font-medium text-primary underline-offset-4 hover:underline"
            >
              {t('requestDemo')}
            </a>
          </p>
        )}
      </main>
    </div>
  )
}

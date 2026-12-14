import { LogOut } from 'lucide-react'
import { type ReactNode, useState } from 'react'
import { useTranslations } from 'use-intl'

import { Button } from '@/components/ui/button'
import { useSignOut } from '@/lib/account-actions'

/** The pages that stand before the app (lock sites, site locked, no sites): logo and sign out. */
export function GateLayout({ children }: { children: ReactNode }) {
  const t = useTranslations('sites.gate')
  const signOut = useSignOut()
  const [leaving, setLeaving] = useState(false)
  return (
    <div className="min-h-svh bg-background">
      <header className="flex h-14 items-center justify-between border-b bg-card px-4 sm:px-6">
        <img
          src="/growlity-logo.svg"
          alt="Growlity"
          width={108}
          height={32}
          className="h-7 w-fit dark:hidden"
        />
        <img
          src="/growlity-logo-white.svg"
          alt="Growlity"
          width={108}
          height={32}
          className="hidden h-7 w-fit dark:block"
        />
        <Button
          variant="ghost"
          disabled={leaving}
          onClick={() => {
            setLeaving(true)
            void signOut()
          }}
        >
          <LogOut data-icon="inline-start" />
          {leaving ? t('signingOut') : t('signOut')}
        </Button>
      </header>
      <main className="mx-auto w-full max-w-2xl px-4 py-12 sm:py-16">{children}</main>
    </div>
  )
}

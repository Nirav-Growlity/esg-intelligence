import { useQueryClient } from '@tanstack/react-query'
import { useNavigate } from '@tanstack/react-router'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { signOut } from '@/api/auth'
import { accountsStartLoginAs, accountsStopLoginAs } from '@/api/generated/accounts/accounts'
import { errorMessage } from '@/lib/errors'
import { clearLocaleCookies, resetAppLocaleCookie } from '@/lib/locale'
import { showCookieLocale, showEnglish } from '@/lib/locale-store'

import { ORG_HOME } from './access'

/** Sign out: a failure still lands on sign-in, as today. */
export function useSignOut() {
  const t = useTranslations('app.userMenu')
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  return async () => {
    await signOut().catch(() => undefined)
    queryClient.clear()
    // Today's sign-out drops the language cookies (DropdownList.tsx:79-86).
    clearLocaleCookies()
    showEnglish()
    toast.success(t('loggedOut'))
    await navigate({ to: '/login' })
  }
}

/** Ends login as; the badge returns to the admin panel, the profile menu to the root. */
export function useStopLoginAs() {
  const t = useTranslations('app.userMenu')
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  return async (to: '/admin' | '/') => {
    try {
      await accountsStopLoginAs({})
      queryClient.clear()
      // Today resets app_locale only; NEXT_LOCALE, read first, stays (DropdownList.tsx:79).
      resetAppLocaleCookie()
      await showCookieLocale()
      toast.success(t('returned'))
      await navigate({ to })
    } catch (error) {
      toast.error(errorMessage(error, t('impersonateFailed')))
    }
  }
}

/** "Manage data": log in as the org's first active Org Admin (accounts.md, login as). */
export function useStartLoginAs() {
  const t = useTranslations('app.userMenu')
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  return async (orgId: string) => {
    try {
      await accountsStartLoginAs({ orgId })
      queryClient.clear()
      await navigate({ href: ORG_HOME })
    } catch (error) {
      toast.error(errorMessage(error, t('impersonateFailed')))
    }
  }
}

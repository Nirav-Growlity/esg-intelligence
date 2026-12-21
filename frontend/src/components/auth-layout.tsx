import { type ReactNode, useEffect, useState } from 'react'
import { useTranslations } from 'use-intl'

import { reducedMotion } from '@/lib/motion'
import { PHOTO_HOLD_MS } from '@/lib/sign-in'
import { cn } from '@/lib/utils'

const DEMO_URL = 'https://growlity.com/esg-intelligence'
const PHOTOS = [1, 2, 3, 4, 5].map((n) => `/images/auth/horizon-${n}`)

/** Sign-in, reset and invitation pages: a full-page landscape, the slogan, and the form in one card. */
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
    <div className="relative isolate flex min-h-svh flex-col items-center px-4 pt-[10svh] pb-12">
      <Horizon />
      <p className="max-w-[18ch] text-center text-4xl leading-[1.05] font-medium tracking-[-0.025em] text-balance text-white [text-shadow:0_1px_24px_rgb(12_32_72/0.4)] sm:text-5xl">
        {t('tagline')}
      </p>
      <main
        data-auth-card
        className="mt-10 flex w-full max-w-[26rem] flex-col gap-6 rounded-xl border bg-card p-6 shadow-lg shadow-blue-950/30 sm:p-8"
      >
        <img
          src="/growlity-logo.svg"
          alt="Growlity"
          width={108}
          height={32}
          className="mx-auto h-8 w-fit"
        />
        <h1 className="text-center text-xl font-medium tracking-[-0.02em]">{title}</h1>
        {children}
        {footer && (
          <p className="border-t pt-5 text-center text-sm text-muted-foreground">
            {t('newToPlatform')}{' '}
            <a
              href={DEMO_URL}
              target="_blank"
              rel="noreferrer"
              className="font-medium whitespace-nowrap text-primary underline-offset-4 hover:underline"
            >
              {t('requestDemo')}
            </a>
          </p>
        )}
      </main>
    </div>
  )
}

/** The landscape slideshow. Only the shown photo and the next one are in the page, so each loads just
 * before its turn. Each photo fades in over the last one, which stays whole beneath it, so the change
 * never dips through to the page. */
function Horizon() {
  const [reduced] = useState(reducedMotion)
  const [tick, setTick] = useState(0)
  useEffect(() => {
    if (reduced) return
    const id = window.setInterval(() => setTick((n) => n + 1), PHOTO_HOLD_MS)
    return () => window.clearInterval(id)
  }, [reduced])
  const shown = tick % PHOTOS.length
  const previous = tick === 0 ? -1 : (tick - 1) % PHOTOS.length
  const mounted = reduced ? 1 : Math.min(PHOTOS.length, tick + 2)
  return (
    <div aria-hidden data-auth-photos className="fixed inset-0 -z-10 overflow-hidden bg-primary">
      {PHOTOS.slice(0, mounted).map((base, i) => (
        <img
          key={base}
          data-photo={i}
          data-active={i === shown ? '' : undefined}
          src={`${base}-1920.webp`}
          srcSet={`${base}-1280.webp 1280w, ${base}-1920.webp 1920w`}
          sizes="100vw"
          alt=""
          decoding="async"
          fetchPriority={i === 0 ? 'high' : 'low'}
          className={cn(
            'absolute inset-0 size-full object-cover',
            i === shown &&
              'z-10 scale-100 opacity-100 transition-[opacity,scale] duration-[1400ms,10000ms] ease-out',
            i === previous && 'scale-100 opacity-100',
            i !== shown && i !== previous && 'scale-[1.06] opacity-0',
          )}
        />
      ))}
    </div>
  )
}

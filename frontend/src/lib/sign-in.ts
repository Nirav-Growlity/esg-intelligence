import { reducedMotion, shake } from '@/lib/motion'

/** How long each sign-in photo shows before the next fades in (ADR 0029 P2). */
export const PHOTO_HOLD_MS = 8000

/** A short sideways shake of the sign-in card when a sign-in is refused (ADR 0029 P5). */
export function shakeCard() {
  shake(document.querySelector('[data-auth-card]'))
}

/** Runs the final move into the app inside a `sign-in` view transition (ADR 0029 P6). The caller
 * loads the landing page first, so the page swap inside is quick and the sign-in page never
 * freezes waiting on the network. Without typed view transitions, or under reduced motion, it
 * just moves. */
export async function enterApp(go: () => Promise<void>) {
  if (reducedMotion() || !CSS.supports('selector(:active-view-transition-type(a))')) return go()
  await document.startViewTransition({ update: go, types: ['sign-in'] }).updateCallbackDone
}

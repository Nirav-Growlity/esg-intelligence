// Small one-shot animations from DESIGN.md, run with the Web Animations API so they never fight
// a component's own transitions. Each does nothing when motion is reduced.

const EASE_OUT = 'cubic-bezier(0.23, 1, 0.32, 1)'

export const reducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches

function canAnimate(el: Element | null | undefined): el is Element {
  return !!el && 'animate' in el && !reducedMotion()
}

/** A short sideways shake, for something refused. */
export function shake(el: Element | null | undefined) {
  if (!canAnimate(el)) return
  el.animate(
    [0, -8, 7, -5, 3, 0].map((x) => ({ translate: `${x}px` })),
    { duration: 420, easing: EASE_OUT },
  )
}

/** One short pulse on the thing that succeeded. */
export function pulse(el: Element | null | undefined) {
  if (!canAnimate(el)) return
  el.animate([{ scale: '1' }, { scale: '1.04' }, { scale: '1' }], {
    duration: 280,
    easing: EASE_OUT,
  })
}

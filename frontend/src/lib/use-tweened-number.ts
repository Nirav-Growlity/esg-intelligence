import { useEffect, useRef, useState } from 'react'

const reducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches

// Quintic ease-out: most of the distance early, so the new figure reads almost at once.
const easeOut = (t: number) => 1 - (1 - t) ** 5

/** A figure that moves from its old value to a new one when it changes (ADR 0028). The first
 * value shows at once; an interrupted move starts again from where it is; reduced motion jumps. */
export function useTweenedNumber(value: number, duration = 500): number {
  const [shown, setShown] = useState(value)
  const current = useRef(value)

  useEffect(() => {
    const from = current.current
    if (from === value || reducedMotion()) {
      current.current = value
      return
    }
    const start = performance.now()
    let frame = requestAnimationFrame(function tick(time) {
      const progress = Math.min(Math.max((time - start) / duration, 0), 1)
      const next = progress >= 1 ? value : from + (value - from) * easeOut(progress)
      current.current = next
      setShown(next)
      if (progress < 1) frame = requestAnimationFrame(tick)
    })
    return () => cancelAnimationFrame(frame)
  }, [value, duration])

  return reducedMotion() ? value : shown
}

import { type ComponentProps, useEffect, useRef, useState } from 'react'

import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

const HOLD_MS = 1000

/** A really destructive action: it runs only after a press and hold of about a second, with the
 * fill showing progress. Releasing early cancels; Enter and Space hold the same way (DESIGN.md,
 * "Hold to confirm"). The fill follows the clock, so it also shows under reduced motion. A click
 * that no pointer or key produced (as some assistive tools send) confirms at once, since those
 * users can't hold. */
export function HoldButton({
  onConfirm,
  className,
  pending,
  children,
  ...props
}: Omit<ComponentProps<typeof Button>, 'onClick'> & { onConfirm: () => void }) {
  const [progress, setProgress] = useState(0)
  const started = useRef<number | null>(null)
  const frame = useRef(0)
  const fromKey = useRef(false)
  // The hold confirms with the action as it is when the hold ends, not when it began.
  const confirm = useRef(onConfirm)
  useEffect(() => {
    confirm.current = onConfirm
  })

  const stop = () => {
    cancelAnimationFrame(frame.current)
    started.current = null
    setProgress(0)
  }
  const begin = () => {
    if (pending || started.current !== null) return
    started.current = performance.now()
    const tick = (now: number) => {
      if (started.current === null) return
      const done = Math.min(1, (now - started.current) / HOLD_MS)
      setProgress(done)
      if (done < 1) {
        frame.current = requestAnimationFrame(tick)
        return
      }
      stop()
      confirm.current()
    }
    frame.current = requestAnimationFrame(tick)
  }
  useEffect(() => () => cancelAnimationFrame(frame.current), [])

  const holdKey = (key: string) => key === 'Enter' || key === ' '
  return (
    <Button
      variant="destructive"
      {...props}
      pending={pending}
      // A finger that drifts would otherwise start a pan and cancel the hold.
      className={cn('relative isolate touch-none overflow-hidden', className)}
      onPointerDown={(e) => {
        if (e.button === 0) begin()
      }}
      onPointerUp={stop}
      onPointerLeave={stop}
      onPointerCancel={stop}
      onContextMenu={(e) => e.preventDefault()}
      onBlur={() => {
        stop()
        fromKey.current = false
      }}
      onKeyDown={(e) => {
        if (!holdKey(e.key)) return
        e.preventDefault()
        fromKey.current = true
        if (!e.repeat) begin()
      }}
      onKeyUp={(e) => {
        if (!holdKey(e.key)) return
        e.preventDefault()
        stop()
        setTimeout(() => {
          fromKey.current = false
        })
      }}
      onClick={(e) => {
        if (e.detail !== 0 || fromKey.current || started.current !== null || pending) return
        confirm.current()
      }}
    >
      <span
        aria-hidden
        data-hold-fill
        className="absolute inset-0 -z-10 origin-left bg-destructive/25"
        style={{ scale: `${progress} 1` }}
      />
      {children}
    </Button>
  )
}

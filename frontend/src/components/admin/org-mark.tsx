import { useState } from 'react'

import { initials } from '@/lib/initials'
import { cn } from '@/lib/utils'

const SIZES = {
  sm: 'size-6 rounded-sm text-[0.625rem]',
  md: 'size-9 rounded-md text-xs',
  lg: 'size-11 rounded-lg text-base',
} as const

/** An organization as its logo, or its initials; the name is always beside it. */
export function OrgMark({
  name,
  logoUrl,
  size = 'md',
  className,
}: {
  name: string
  logoUrl?: string | null
  size?: keyof typeof SIZES
  className?: string
}) {
  const [broken, setBroken] = useState<string | null>(null)
  return (
    <span
      aria-hidden
      className={cn(
        'flex shrink-0 items-center justify-center overflow-hidden border bg-muted font-medium text-muted-foreground',
        SIZES[size],
        className,
      )}
    >
      {logoUrl && broken !== logoUrl ? (
        // Logos are drawn for white paper, so they keep it in dark mode.
        <img
          src={logoUrl}
          alt=""
          loading="lazy"
          onError={() => setBroken(logoUrl)}
          className="size-full bg-white object-contain p-0.5"
        />
      ) : (
        initials(name)
      )}
    </span>
  )
}

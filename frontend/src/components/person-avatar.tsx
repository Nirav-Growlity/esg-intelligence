import { UserRound } from 'lucide-react'
import type { ComponentProps } from 'react'

import { Avatar, AvatarFallback } from '@/components/ui/avatar'
import { cn } from '@/lib/utils'

function initials(name: string) {
  const parts = name.trim().split(/\s+/)
  return ((parts[0]?.[0] ?? '') + (parts.length > 1 ? (parts.at(-1)?.[0] ?? '') : '')).toUpperCase()
}

/** A person as their initials; decoration, since the name is always beside it or on the button. */
export function PersonAvatar({
  name,
  className,
  size,
}: { name: string } & Pick<ComponentProps<typeof Avatar>, 'size' | 'className'>) {
  return (
    <Avatar aria-hidden size={size} className={className}>
      <AvatarFallback
        className={cn(
          'bg-accent text-xs font-medium text-accent-foreground',
          size === 'sm' && 'text-[0.625rem]!',
        )}
      >
        {initials(name) || <UserRound className="size-4" />}
      </AvatarFallback>
    </Avatar>
  )
}

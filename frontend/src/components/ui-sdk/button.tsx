import * as React from 'react'
import { Button as ButtonPrimitive } from '@ui-sdk/react/button'
import { type VariantProps } from 'class-variance-authority'
import { cn } from 'cn'

import { buttonVariants } from '@/components/ui/button'

/** UI SDK behaviour, the app's own button look (ADR 0002, 0023 and 0025). */
function Button({
  className,
  variant = 'default',
  size = 'default',
  ...props
}: React.ComponentProps<typeof ButtonPrimitive> & VariantProps<typeof buttonVariants>) {
  return (
    <ButtonPrimitive
      data-slot="button"
      className={cn(buttonVariants({ variant, size, className }))}
      {...props}
    />
  )
}

export { Button }

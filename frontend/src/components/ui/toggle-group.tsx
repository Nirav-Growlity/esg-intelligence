'use client'

import * as React from 'react'
import { Toggle as TogglePrimitive } from '@base-ui/react/toggle'
import { ToggleGroup as ToggleGroupPrimitive } from '@base-ui/react/toggle-group'
import { type VariantProps } from 'class-variance-authority'
import { cn } from 'cn'
import { motion, useReducedMotion } from 'motion/react'

import { toggleVariants } from '@/components/ui/toggle'

const ToggleGroupContext = React.createContext<
  VariantProps<typeof toggleVariants> & {
    spacing?: number
    orientation?: 'horizontal' | 'vertical'
    /** The pressed values of a controlled group and the id its gliding pill shares. */
    pressed?: readonly unknown[]
    pillId?: string
  }
>({
  size: 'default',
  variant: 'default',
  spacing: 2,
  orientation: 'horizontal',
})

function ToggleGroup({
  className,
  variant,
  size,
  spacing = 2,
  orientation = 'horizontal',
  children,
  value,
  ...props
}: ToggleGroupPrimitive.Props &
  VariantProps<typeof toggleVariants> & {
    spacing?: number
    orientation?: 'horizontal' | 'vertical'
  }) {
  const pillId = React.useId()
  return (
    <ToggleGroupPrimitive
      data-slot="toggle-group"
      data-variant={variant}
      data-size={size}
      data-spacing={spacing}
      data-orientation={orientation}
      value={value}
      style={{ '--gap': spacing } as React.CSSProperties}
      className={cn(
        'group/toggle-group flex w-fit flex-row items-center gap-[--spacing(var(--gap))] rounded-md data-[size=sm]:rounded-[min(var(--radius-md),10px)] data-[spacing=0]:rounded-lg data-[spacing=0]:bg-well data-[spacing=0]:p-0.75 data-[spacing=0]:shadow-well data-vertical:flex-col data-vertical:items-stretch',
        className,
      )}
      {...props}
    >
      <ToggleGroupContext.Provider
        value={{ variant, size, spacing, orientation, pressed: value, pillId }}
      >
        {children}
      </ToggleGroupContext.Provider>
    </ToggleGroupPrimitive>
  )
}

function ToggleGroupItem({
  className,
  children,
  variant = 'default',
  size = 'default',
  ...props
}: TogglePrimitive.Props & VariantProps<typeof toggleVariants>) {
  const context = React.useContext(ToggleGroupContext)
  const reduced = useReducedMotion()
  // A controlled group draws its pressed background as one pill that glides between items.
  const glides = context.pressed !== undefined
  const pressed = glides && context.pressed?.includes(props.value)

  return (
    <TogglePrimitive
      data-slot="toggle-group-item"
      data-variant={context.variant || variant}
      data-size={context.size || size}
      data-spacing={context.spacing}
      className={cn(
        'shrink-0 group-data-[spacing=0]/toggle-group:min-h-6.5 group-data-[spacing=0]/toggle-group:border-transparent group-data-[spacing=0]/toggle-group:text-muted-foreground group-data-[spacing=0]/toggle-group:hover:bg-transparent focus:z-10 focus-visible:z-10 group-data-[spacing=0]/toggle-group:aria-pressed:text-foreground group-data-[spacing=0]/toggle-group:data-[size=sm]:min-h-5.5',
        toggleVariants({
          variant: context.variant || variant,
          size: context.size || size,
        }),
        glides && 'relative isolate aria-pressed:bg-transparent',
        className,
      )}
      {...props}
    >
      {pressed && (
        <motion.span
          aria-hidden
          data-slot="toggle-group-pill"
          layoutId={context.pillId}
          transition={{ duration: reduced ? 0 : 0.2, ease: [0.77, 0, 0.175, 1] }}
          className="absolute -inset-px -z-10 rounded-[inherit] bg-muted group-data-[spacing=0]/toggle-group:bg-linear-to-b group-data-[spacing=0]/toggle-group:from-raised-top group-data-[spacing=0]/toggle-group:to-raised group-data-[spacing=0]/toggle-group:shadow-raised"
        />
      )}
      {children}
    </TogglePrimitive>
  )
}

export { ToggleGroup, ToggleGroupItem }

import type { ComponentPropsWithRef } from 'react'
import { Tooltip as Primitive } from 'radix-ui'
import { cn } from '@/utils/cn'

export const TooltipProvider = Primitive.Provider
export const Tooltip = Primitive.Root
export const TooltipTrigger = Primitive.Trigger

type ContentProps = ComponentPropsWithRef<typeof Primitive.Content> & { container?: HTMLElement | null }

export function TooltipContent({ container, className, sideOffset = 7, ...props }: ContentProps) {
  return (
    <Primitive.Portal container={container}>
      <Primitive.Content sideOffset={sideOffset} className={cn('z-50 rounded-lg border border-border bg-popover text-popover-foreground shadow-panel px-3 py-1.5 text-xs', className)} {...props} />
    </Primitive.Portal>
  )
}

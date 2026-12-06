import type { ComponentPropsWithRef } from 'react'
import { DropdownMenu as Primitive } from 'radix-ui'
import { cn } from '@/utils/cn'

export const DropdownMenu = Primitive.Root
export const DropdownMenuTrigger = Primitive.Trigger
export const DropdownMenuGroup = Primitive.Group

type ContentProps = ComponentPropsWithRef<typeof Primitive.Content> & { container?: HTMLElement | null }

export function DropdownMenuContent({ container, className, sideOffset = 5, ...props }: ContentProps) {
  return (
    <Primitive.Portal container={container}>
      <Primitive.Content sideOffset={sideOffset} className={cn('z-50 rounded-lg border border-border bg-popover text-popover-foreground shadow-panel min-w-40 p-1', className)} {...props} />
    </Primitive.Portal>
  )
}

export function DropdownMenuItem({ className, ...props }: ComponentPropsWithRef<typeof Primitive.Item>) {
  return <Primitive.Item className={cn('interactive relative flex cursor-default select-none items-center gap-2 rounded-md px-3 py-2 text-sm outline-none data-[highlighted]:bg-accent data-[highlighted]:text-accent-foreground data-[disabled]:opacity-50', className)} {...props} />
}

export function DropdownMenuSeparator({ className, ...props }: ComponentPropsWithRef<typeof Primitive.Separator>) {
  return <Primitive.Separator className={cn('my-1 h-px bg-border', className)} {...props} />
}

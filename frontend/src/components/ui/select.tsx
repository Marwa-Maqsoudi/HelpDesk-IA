import type { ComponentPropsWithRef } from 'react'
import { Check, ChevronDown, ChevronUp } from 'lucide-react'
import { Select as Primitive } from 'radix-ui'
import { cn } from '@/utils/cn'

export const Select = Primitive.Root
export const SelectValue = Primitive.Value
export const SelectGroup = Primitive.Group
export const SelectLabel = Primitive.Label

type SelectTriggerProps = ComponentPropsWithRef<typeof Primitive.Trigger> & { compact?: boolean }

export function SelectTrigger({ className, children, compact = false, ...props }: SelectTriggerProps) {
  return (
    <Primitive.Trigger
      className={cn(
        'focus-ring interactive flex min-h-10 w-full items-center justify-between gap-2 rounded-md border border-input bg-card px-3 text-sm disabled:opacity-50 data-[placeholder]:text-muted-foreground',
        compact && 'min-h-11 justify-center border-border bg-transparent px-2 hover:border-input hover:bg-muted data-[state=open]:bg-muted',
        className,
      )}
      {...props}
    >
      {children}
      {!compact && <Primitive.Icon asChild><ChevronDown aria-hidden="true" className="size-4 opacity-70" /></Primitive.Icon>}
    </Primitive.Trigger>
  )
}

type SelectContentProps = ComponentPropsWithRef<typeof Primitive.Content> & { container?: HTMLElement | null }

export function SelectContent({ container, className, children, sideOffset = 5, ...props }: SelectContentProps) {
  return (
    <Primitive.Portal container={container}>
      <Primitive.Content position="popper" sideOffset={sideOffset} className={cn('z-50 rounded-lg border border-border bg-popover text-popover-foreground shadow-panel min-w-[var(--radix-select-trigger-width)] max-h-[var(--radix-select-content-available-height)]', className)} {...props}>
        <Primitive.ScrollUpButton className="flex justify-center p-1"><ChevronUp aria-hidden="true" className="size-4" /></Primitive.ScrollUpButton>
        <Primitive.Viewport className="p-1">{children}</Primitive.Viewport>
        <Primitive.ScrollDownButton className="flex justify-center p-1"><ChevronDown aria-hidden="true" className="size-4" /></Primitive.ScrollDownButton>
      </Primitive.Content>
    </Primitive.Portal>
  )
}

export function SelectItem({ className, children, ...props }: ComponentPropsWithRef<typeof Primitive.Item>) {
  return (
    <Primitive.Item className={cn('interactive relative flex cursor-default select-none items-center gap-2 rounded-md px-3 py-2 text-sm outline-none data-[highlighted]:bg-accent data-[highlighted]:text-accent-foreground data-[disabled]:opacity-50 pr-8', className)} {...props}>
      <Primitive.ItemText>{children}</Primitive.ItemText>
      <Primitive.ItemIndicator className="absolute right-2"><Check aria-hidden="true" className="size-4" /></Primitive.ItemIndicator>
    </Primitive.Item>
  )
}

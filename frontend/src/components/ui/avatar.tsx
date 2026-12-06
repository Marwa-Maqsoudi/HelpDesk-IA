import type { ComponentPropsWithRef } from 'react'
import { Avatar as Primitive } from 'radix-ui'
import { cn } from '@/utils/cn'

export function Avatar({ className, ...props }: ComponentPropsWithRef<typeof Primitive.Root>) {
  return <Primitive.Root className={cn('relative inline-flex size-10 shrink-0 overflow-hidden rounded-full', className)} {...props} />
}

export function AvatarImage({ className, ...props }: ComponentPropsWithRef<typeof Primitive.Image>) {
  return <Primitive.Image className={cn('size-full object-cover', className)} {...props} />
}

export function AvatarFallback({ className, ...props }: ComponentPropsWithRef<typeof Primitive.Fallback>) {
  return <Primitive.Fallback className={cn('grid size-full place-items-center bg-accent text-sm font-semibold text-accent-foreground', className)} {...props} />
}

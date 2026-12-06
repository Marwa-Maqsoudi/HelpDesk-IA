import type { ComponentPropsWithRef } from 'react'
import { Switch as Primitive } from 'radix-ui'
import { cn } from '@/utils/cn'

export function Switch({ children, className, ...props }: ComponentPropsWithRef<typeof Primitive.Root>) {
  return <Primitive.Root className={cn('focus-ring interactive inline-flex h-6 w-11 shrink-0 items-center rounded-full border border-input bg-muted px-0.5 disabled:opacity-50 data-[state=checked]:border-primary data-[state=checked]:bg-primary', className)} {...props}><Primitive.Thumb className="size-4 rounded-full bg-muted-foreground motion-safe:transition-transform data-[state=checked]:translate-x-5 data-[state=checked]:bg-primary-foreground" />{children}</Primitive.Root>
}

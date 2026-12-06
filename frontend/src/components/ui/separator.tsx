import type { ComponentPropsWithRef } from 'react'
import { Separator as Primitive } from 'radix-ui'
import { cn } from '@/utils/cn'

export function Separator({ className, decorative = true, ...props }: ComponentPropsWithRef<typeof Primitive.Root>) {
  return <Primitive.Root decorative={decorative} className={cn('shrink-0 bg-border data-[orientation=horizontal]:h-px data-[orientation=horizontal]:w-full data-[orientation=vertical]:h-full data-[orientation=vertical]:w-px', className)} {...props} />
}

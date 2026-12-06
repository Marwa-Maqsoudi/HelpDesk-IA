import type { ComponentPropsWithRef } from 'react'
import { Label as Primitive } from 'radix-ui'
import { cn } from '@/utils/cn'

export function Label({ className, ...props }: ComponentPropsWithRef<typeof Primitive.Root>) {
  return <Primitive.Root className={cn('text-sm font-medium', className)} {...props} />
}

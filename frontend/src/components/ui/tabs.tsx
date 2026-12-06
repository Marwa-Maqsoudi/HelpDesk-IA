import type { ComponentPropsWithRef } from 'react'
import { Tabs as Primitive } from 'radix-ui'
import { cn } from '@/utils/cn'

export const Tabs = Primitive.Root

export function TabsList({ className, ...props }: ComponentPropsWithRef<typeof Primitive.List>) {
  return <Primitive.List className={cn('inline-flex max-w-full flex-wrap gap-1 rounded-lg bg-muted p-1', className)} {...props} />
}

export function TabsTrigger({ className, ...props }: ComponentPropsWithRef<typeof Primitive.Trigger>) {
  return <Primitive.Trigger className={cn('focus-ring interactive rounded-md px-3 py-2 text-sm font-medium text-muted-foreground disabled:opacity-50 data-[state=active]:bg-card data-[state=active]:text-foreground data-[state=active]:shadow-panel', className)} {...props} />
}

export function TabsContent({ className, ...props }: ComponentPropsWithRef<typeof Primitive.Content>) {
  return <Primitive.Content className={cn('focus-ring mt-4 rounded-sm', className)} {...props} />
}

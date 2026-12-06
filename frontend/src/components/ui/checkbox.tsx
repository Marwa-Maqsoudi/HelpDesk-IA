import type { ComponentPropsWithRef } from 'react'
import { Check, Minus } from 'lucide-react'
import { Checkbox as Primitive } from 'radix-ui'
import { cn } from '@/utils/cn'

export function Checkbox({ children, className, ...props }: ComponentPropsWithRef<typeof Primitive.Root>) {
  return <Primitive.Root className={cn('focus-ring interactive grid size-5 shrink-0 place-items-center rounded-sm border border-input bg-card disabled:opacity-50 data-[state=checked]:border-primary data-[state=checked]:bg-primary data-[state=checked]:text-primary-foreground data-[state=indeterminate]:bg-primary data-[state=indeterminate]:text-primary-foreground', className)} {...props}><Primitive.Indicator className="group"><Check aria-hidden="true" className="size-3.5 group-data-[state=indeterminate]:hidden" /><Minus aria-hidden="true" className="hidden size-3.5 group-data-[state=indeterminate]:block" /></Primitive.Indicator>{children}</Primitive.Root>
}

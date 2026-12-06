import type { ComponentPropsWithRef } from 'react'
import { cn } from '@/utils/cn'

export function Input({ className, ...props }: ComponentPropsWithRef<'input'>) {
  return <input className={cn('focus-ring interactive h-10 w-full rounded-md border border-input bg-card px-3 text-sm placeholder:text-muted-foreground disabled:opacity-50 aria-invalid:border-danger', className)} {...props} />
}

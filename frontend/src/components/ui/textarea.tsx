import type { ComponentPropsWithRef } from 'react'
import { cn } from '@/utils/cn'

export function Textarea({ className, ...props }: ComponentPropsWithRef<'textarea'>) {
  return <textarea className={cn('focus-ring interactive min-h-24 w-full rounded-md border border-input bg-card px-3 py-2 text-sm placeholder:text-muted-foreground disabled:opacity-50 aria-invalid:border-danger', className)} {...props} />
}

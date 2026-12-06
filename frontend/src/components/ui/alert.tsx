import type { ComponentPropsWithRef } from 'react'
import { cn } from '@/utils/cn'

export function Alert({ className, ...props }: ComponentPropsWithRef<'div'>) {
  return <div className={cn('rounded-lg border border-danger/25 bg-danger-soft p-4 text-danger', className)} {...props} />
}

export function AlertTitle({ className, ...props }: ComponentPropsWithRef<'h3'>) {
  return <h3 className={cn('font-semibold', className)} {...props} />
}

export function AlertDescription({ className, ...props }: ComponentPropsWithRef<'p'>) {
  return <p className={cn('mt-1 text-sm', className)} {...props} />
}

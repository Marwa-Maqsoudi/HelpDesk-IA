import type { ComponentPropsWithRef } from 'react'
import { cn } from '@/utils/cn'

export function Skeleton({ className, ...props }: ComponentPropsWithRef<'div'>) {
  return <div aria-hidden="true" className={cn('rounded-md bg-muted', className)} {...props} />
}

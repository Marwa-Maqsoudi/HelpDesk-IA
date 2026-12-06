import type { ComponentPropsWithRef } from 'react'
import { cn } from '@/utils/cn'

export function Table({ className, ...props }: ComponentPropsWithRef<'table'>) {
  return <div className="overflow-x-auto"><table className={cn('w-full text-left text-sm', className)} {...props} /></div>
}

export function TableHeader({ className, ...props }: ComponentPropsWithRef<'thead'>) {
  return <thead className={cn('border-b border-border bg-muted text-muted-foreground', className)} {...props} />
}

export function TableBody({ className, ...props }: ComponentPropsWithRef<'tbody'>) {
  return <tbody className={cn('divide-y divide-border', className)} {...props} />
}

export function TableRow({ className, ...props }: ComponentPropsWithRef<'tr'>) {
  return <tr className={cn('interactive hover:bg-muted/60', className)} {...props} />
}

export function TableHead({ className, ...props }: ComponentPropsWithRef<'th'>) {
  return <th scope="col" className={cn('whitespace-nowrap px-4 py-3 font-semibold', className)} {...props} />
}

export function TableCell({ className, ...props }: ComponentPropsWithRef<'td'>) {
  return <td className={cn('px-4 py-3', className)} {...props} />
}

export function TableCaption({ className, ...props }: ComponentPropsWithRef<'caption'>) {
  return <caption className={cn('caption-bottom px-4 py-3 text-sm text-muted-foreground', className)} {...props} />
}

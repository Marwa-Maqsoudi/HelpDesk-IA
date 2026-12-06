import type { ComponentPropsWithRef } from 'react'
import { Progress as Primitive } from 'radix-ui'
import { cn } from '@/utils/cn'

export function Progress({ value = null, max = 100, className, ...props }: ComponentPropsWithRef<typeof Primitive.Root>) {
  const maximum = Number.isFinite(max) && max > 0 ? max : 100
  const current = value === null || !Number.isFinite(value) ? null : Math.max(0, Math.min(maximum, value))
  return (
    <Primitive.Root value={current} max={maximum} className={cn('h-2 overflow-hidden rounded-full bg-muted', className)} {...props}>
      <Primitive.Indicator className="h-full rounded-full bg-signature motion-safe:transition-[width]" style={{ width: current === null ? '35%' : `${current / maximum * 100}%` }} />
    </Primitive.Root>
  )
}

import type { ComponentPropsWithRef } from 'react'
import { cva, type VariantProps } from 'class-variance-authority'
import { Slot } from 'radix-ui'
import { cn } from '@/utils/cn'

const variants = cva(
  'interactive inline-flex min-h-10 items-center justify-center gap-2 rounded-md px-4 py-2 text-sm font-semibold focus-ring disabled:pointer-events-none disabled:opacity-50 [&_svg]:size-4',
  {
    variants: {
      variant: {
        primary: 'bg-primary text-primary-foreground hover:brightness-90',
        secondary: 'bg-secondary text-secondary-foreground hover:bg-muted',
        outline: 'border border-input bg-card text-foreground hover:bg-muted',
        ghost: 'text-foreground hover:bg-muted',
        destructive: 'bg-destructive text-destructive-foreground hover:brightness-90',
        gradient: 'bg-signature-action text-white hover:shadow-glow',
      },
    },
    defaultVariants: { variant: 'primary' },
  },
)

type ButtonProps = ComponentPropsWithRef<'button'> & VariantProps<typeof variants> & { asChild?: boolean }

export function Button({ asChild, variant, className, type, ...props }: ButtonProps) {
  const classes = cn(variants({ variant }), className)
  if (asChild) return <Slot.Root className={classes} {...props} />
  return <button type={type ?? 'button'} className={classes} {...props} />
}

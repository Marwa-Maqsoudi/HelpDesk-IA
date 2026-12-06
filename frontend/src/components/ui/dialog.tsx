import type { ComponentPropsWithRef } from 'react'
import { X } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Dialog as Primitive } from 'radix-ui'
import { cn } from '@/utils/cn'

export const Dialog = Primitive.Root
export const DialogTrigger = Primitive.Trigger
export const DialogClose = Primitive.Close

type DialogContentProps = ComponentPropsWithRef<typeof Primitive.Content> & { container?: HTMLElement | null }

export function DialogContent({ container, className, children, ...props }: DialogContentProps) {
  const { t } = useTranslation('common')
  return (
    <Primitive.Portal container={container}>
      <Primitive.Overlay className="fixed inset-0 z-50 bg-black/60" />
      <Primitive.Content className={cn('z-50 rounded-lg border border-border bg-popover text-popover-foreground shadow-panel fixed left-1/2 top-1/2 grid max-h-[90dvh] w-[calc(100%-2rem)] max-w-md -translate-x-1/2 -translate-y-1/2 gap-4 overflow-y-auto p-6', className)} {...props}>
        {children}
        <Primitive.Close aria-label={t('close')} className="focus-ring interactive absolute right-3 top-3 rounded-md p-2 text-muted-foreground hover:bg-muted"><X aria-hidden="true" className="size-4" /></Primitive.Close>
      </Primitive.Content>
    </Primitive.Portal>
  )
}

export function DialogTitle({ className, ...props }: ComponentPropsWithRef<typeof Primitive.Title>) {
  return <Primitive.Title className={cn('pr-8 text-lg font-semibold tracking-tight', className)} {...props} />
}

export function DialogDescription({ className, ...props }: ComponentPropsWithRef<typeof Primitive.Description>) {
  return <Primitive.Description className={cn('text-sm text-muted-foreground', className)} {...props} />
}

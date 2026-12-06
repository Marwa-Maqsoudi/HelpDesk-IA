import { LoaderCircle } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { cn } from '@/utils/cn'

export function LoadingSpinner({ label, className }: { label?: string; className?: string }) {
  const { t } = useTranslation('common')
  return (
    <span role="status" className={cn('inline-flex items-center gap-2 text-sm text-muted-foreground', className)}>
      <LoaderCircle aria-hidden="true" className="size-4 text-primary motion-safe:animate-spin" />
      {label ?? t('loading')}
    </span>
  )
}

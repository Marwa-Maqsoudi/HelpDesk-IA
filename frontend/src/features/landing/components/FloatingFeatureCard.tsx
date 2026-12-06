import type { LucideIcon } from 'lucide-react'
import { Card } from '@/components/ui/card'
import { cn } from '@/utils/cn'

export function FloatingFeatureCard({ icon: Icon, title, detail, className }: {
  icon: LucideIcon
  title: string
  detail: string
  className?: string
}) {
  return (
    <li className={cn('hero-feature-card', className)}>
      <Card className="hero-float-surface flex h-full min-w-0 items-start gap-2 rounded-lg px-2.5 py-2.5">
        <span className="grid size-7 shrink-0 place-content-center rounded-md bg-secondary text-primary sm:size-8">
          <Icon aria-hidden="true" className="size-4 sm:size-5" />
        </span>
        <div className="min-w-0">
          <p className="text-[0.75rem] leading-tight font-semibold break-words sm:text-[0.8125rem]">{title}</p>
          <p className="mt-1 text-[0.6875rem] leading-snug break-words text-muted-foreground sm:text-xs">{detail}</p>
        </div>
      </Card>
    </li>
  )
}

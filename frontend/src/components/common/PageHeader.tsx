import type { ReactNode } from 'react'
import { cn } from '@/utils/cn'
import './page-header.css'

export function PageHeader({ title, description, actions, leading, className, variant = 'standard' }: {
  title: ReactNode; description?: ReactNode; actions?: ReactNode; leading?: ReactNode
  className?: string; variant?: 'standard' | 'workspace' | 'support'
}) {
  return <header className={cn('page-heading', className)} data-variant={variant}>
    <div className="page-heading-identity">
      {leading}
      <div className="page-heading-copy"><h1>{title}</h1>{description && <p>{description}</p>}</div>
    </div>
    {actions && <div className="page-heading-actions">{actions}</div>}
  </header>
}

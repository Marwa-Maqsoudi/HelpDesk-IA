import type { ReactNode } from 'react'
import { Card } from '@/components/ui/card'

type StatCardProps = { label: string; value: ReactNode; detail?: string; icon?: ReactNode }

export function StatCard({ label, value, detail, icon }: StatCardProps) {
  return (
    <Card className="p-panel">
      <div className="flex items-center justify-between gap-3">
        <p className="text-sm font-medium text-muted-foreground">{label}</p>
        {icon && <span aria-hidden="true" className="grid size-9 shrink-0 place-items-center rounded-md bg-accent text-accent-foreground [&_svg]:size-4">{icon}</span>}
      </div>
      <p className="mt-2 font-heading text-3xl font-bold tracking-tight tabular-nums">{value}</p>
      {detail && <p className="mt-2 text-xs text-muted-foreground">{detail}</p>}
    </Card>
  )
}

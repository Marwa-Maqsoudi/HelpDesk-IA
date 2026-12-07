import type { LucideIcon } from 'lucide-react'

export function Metric({ label, value, icon: Icon, tone }: {
  label: string; value: number | string; icon: LucideIcon; tone: 'blue' | 'red' | 'purple' | 'green' | 'gold' | 'deep-red'
}) {
  return <article className="org-metric" data-tone={tone}>
    <span className="org-metric-icon"><Icon size={21} aria-hidden="true" /></span>
    <div><p>{label}</p><strong>{value}</strong></div>
  </article>
}

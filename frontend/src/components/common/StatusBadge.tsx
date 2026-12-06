import { useTranslation } from 'react-i18next'
import { Badge } from '@/components/ui/badge'
import type { TicketStatus } from '@/types/ticket'

const statuses = {
  pending: 'warning',
  in_progress: 'info',
  resolved: 'success',
  closed: 'neutral',
} as const satisfies Record<TicketStatus, string>

export function StatusBadge({ status }: { status: TicketStatus }) {
  const { t } = useTranslation('tickets')
  return <Badge tone={statuses[status]}><span aria-hidden="true" className="size-1.5 rounded-full bg-current" />{t(`status.${status}`)}</Badge>
}

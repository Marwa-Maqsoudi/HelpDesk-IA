import { useTranslation } from 'react-i18next'
import { Badge } from '@/components/ui/badge'
import type { TicketUrgency } from '@/types/ticket'

const priorities = {
  low: 'neutral',
  medium: 'info',
  high: 'warning',
  critical: 'danger',
} as const satisfies Record<TicketUrgency, string>

export function PriorityBadge({ urgency }: { urgency: TicketUrgency | null }) {
  const { t } = useTranslation('tickets')
  if (urgency === null) return <Badge>{t('urgency.unspecified')}</Badge>
  return <Badge tone={priorities[urgency]}>{t(`urgency.${urgency}`)}</Badge>
}

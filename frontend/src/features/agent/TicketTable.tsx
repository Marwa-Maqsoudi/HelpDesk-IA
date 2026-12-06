import { ChevronRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { StatusBadge } from '@/components/common/StatusBadge'
import { PriorityBadge } from '@/components/common/PriorityBadge'
import type { Ticket } from './api'
import { ticketReference, useDate } from './hooks'
import { Empty } from './shared'
export function TicketTable({ tickets }: { tickets: Ticket[] }) {
  const { t } = useTranslation('agent')
  const date = useDate()
  if (!tickets.length) return <Empty />
  return <div className="agent-table-wrap"><table className="agent-table">
    <thead><tr>{(['reference', 'subject', 'category', 'priority', 'status', 'language', 'updated', 'openTicket'] as const).map((key) => <th key={key} scope="col">{key === 'openTicket' ? <span className="sr-only">{t(key)}</span> : t(key)}</th>)}</tr></thead>
    <tbody>{tickets.map((ticket) => <tr key={ticket.id}>
      <td><Link className="agent-link" to={`/agent/tickets/${ticket.id}`}>{ticketReference(ticket.id)}</Link></td><td><Link className="agent-subject" to={`/agent/tickets/${ticket.id}`}>{ticket.subject}</Link></td><td>{ticket.category ?? '—'}</td>
      <td data-agent-priority={ticket.urgency}><PriorityBadge urgency={ticket.urgency} /></td><td data-agent-status={ticket.status}><StatusBadge status={ticket.status} /></td><td>{ticket.language ?? '—'}</td><td>{date(ticket.updated_at)}</td><td><Link className="agent-open-ticket" to={`/agent/tickets/${ticket.id}`} aria-label={t('openTicket') + ' ' + ticketReference(ticket.id)}><ChevronRight size={17} /></Link></td>
    </tr>)}</tbody>
  </table></div>
}


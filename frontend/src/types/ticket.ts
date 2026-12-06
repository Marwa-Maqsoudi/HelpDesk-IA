// Mirrors TicketStatus and TicketUrgency in app/schemas/ticket.py.
export type TicketStatus = 'pending' | 'in_progress' | 'resolved' | 'closed'
export type TicketUrgency = 'low' | 'medium' | 'high' | 'critical'

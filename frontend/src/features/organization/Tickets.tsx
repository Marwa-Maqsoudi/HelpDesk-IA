import { useDeferredValue, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { ArrowLeft, Columns3, Grid2X2, List, RotateCcw, Search, SlidersHorizontal } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { StatusBadge } from '@/components/common/StatusBadge'
import { PriorityBadge } from '@/components/common/PriorityBadge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Dialog, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from '@/components/ui/dialog'
import { LoadingSpinner } from '@/components/common/LoadingSpinner'
import { TicketTable } from '@/features/agent/TicketTable'
import { Empty, Pager, Panel, QueryError, TimelineMark } from '@/features/agent/shared'
import { priorities, statuses, ticketReference, useDate, useRecordLabel } from '@/features/agent/hooks'
import type { Answer, CursorPage, Event, Processing } from '@/features/agent/api'
import { useMemberProfiles, useRead, useWrite, type Ticket } from './api'

const categories = ['ACCOUNT', 'ORDER', 'REFUND', 'INVOICE', 'CONTACT', 'PAYMENT', 'FEEDBACK', 'DELIVERY', 'SHIPPING', 'SUBSCRIPTION', 'CANCEL'] as const

const viewModes = [['list', List], ['cards', Grid2X2], ['kanban', Columns3]] as const

export function Tickets() {
  const { t } = useTranslation('organization')
  const { t: labels } = useTranslation('tickets')
  const [page, setPage] = useState(0)
  const [view, setView] = useState<(typeof viewModes)[number][0]>('list')
  const [bucket, setBucket] = useState<'current' | 'unassigned' | 'archives'>('current')
  const [filters, setFilters] = useState<Record<string, string>>({})
  const search = useDeferredValue(filters.search)
  const data = useRead<Ticket[]>(bucket === 'archives' ? '/tickets/deleted' : '/tickets/', {
    ...(bucket === 'archives' ? {} : { ...filters, assigned_to: bucket === 'current' ? filters.assigned_to || undefined : undefined, search: search?.trim() || undefined, unassigned: bucket === 'unassigned' || undefined }),
    skip: page * 10, limit: 11,
  })
  const members = useMemberProfiles()
  const availableCategories = useRead<string[]>('/tickets/filter-categories')
  const categoryOptions = [...new Set<string>([...categories, ...(availableCategories.data ?? [])])]
  const names = new Map(members.data?.map((member) => [member.user_id, member.full_name]))
  const items = data.data?.slice(0, 10) ?? []
  const filter = (key: string, value: string) => {
    setFilters((current) => {
      const next = { ...current }
      if (value) next[key] = value
      else delete next[key]
      return next
    })
    setPage(0)
  }
  return <>
    <header className="org-heading"><h1>{t('tickets')}</h1><Button variant="outline" onClick={() => void data.refetch()}>{t('refresh')}</Button></header>
    {bucket !== 'archives' && <section className="org-filter-panel" aria-label={t('filters')}>
      <div className="org-filter-heading"><h2><SlidersHorizontal size={18} />{t('filters')}</h2>
        <Button variant="ghost" onClick={() => { setFilters({}); setPage(0) }}><RotateCcw />{t('resetFilters')}</Button></div>
      <div className="org-filters org-ticket-filters">
        <label>{t('search')}<span className="org-search-input"><Search size={16} aria-hidden="true" />
          <Input type="search" placeholder={t('ticketSearchPlaceholder')} value={filters.search ?? ''} maxLength={100} onChange={(event) => filter('search', event.target.value)} /></span></label>
        <label>{t('category')}<select value={filters.category ?? ''} onChange={(event) => filter('category', event.target.value)}>
          <option value="">{t('allCategories')}</option>{categoryOptions.map((category) => <option key={category} value={category}>{t(`categories.${category}`, { defaultValue: category })}</option>)}</select></label>
        <label>{t('language')}<select value={filters.language ?? ''} onChange={(event) => filter('language', event.target.value)}>
          <option value="">{t('allLanguages')}</option><option value="en">{t('english')}</option><option value="fr">{t('french')}</option>
        </select></label>
        <label>{t('status')}<select value={filters.status ?? ''} onChange={(event) => filter('status', event.target.value)}><option value="">{t('all')}</option>
          {statuses.map((status) => <option key={status} value={status}>{labels(`status.${status}`)}</option>)}</select></label>
        <label>{t('priority')}<select value={filters.urgency ?? ''} onChange={(event) => filter('urgency', event.target.value)}><option value="">{t('all')}</option>
          {priorities.map((priority) => <option key={priority} value={priority}>{labels(`urgency.${priority}`)}</option>)}</select></label>
        <label>{t('channel')}<select value={filters.channel ?? ''} onChange={(event) => filter('channel', event.target.value)}><option value="">{t('all')}</option>
          {(['form', 'email', 'api'] as const).map((channel) => <option key={channel} value={channel}>{t(channel)}</option>)}</select></label>
        {bucket === 'current' && <label>{t('assignee')}<select value={filters.assigned_to ?? ''} onChange={(event) => filter('assigned_to', event.target.value)}>
          <option value="">{t('allAgents')}</option>{members.data?.filter((item) => item.role === 'member').map((member) =>
            <option key={member.id} value={member.user_id}>{member.full_name}</option>)}</select></label>}
      </div>
      {members.error && <QueryError error={members.error} retry={members.refetch} />}
      {availableCategories.error && <QueryError error={availableCategories.error} retry={availableCategories.refetch} />}
    </section>}
    <div className="org-ticket-controls">
    <div className="org-segment">{(['current', 'unassigned', 'archives'] as const).map((key) => <Button key={key} variant="ghost"
      aria-pressed={bucket === key} onClick={() => { setBucket(key); setPage(0) }}>{t(key)}</Button>)}</div>
    <div className="org-segment">{viewModes.map(([key, Icon]) => <Button key={key} variant="ghost" aria-pressed={view === key}
      onClick={() => setView(key)}><Icon />{t(key)}</Button>)}</div>
    </div>
    {data.error ? <QueryError error={data.error} retry={data.refetch} /> : data.isPending ? <LoadingSpinner /> : items.length === 0 ? <Empty />
      : view === 'list' ? <TicketTable tickets={items} ticketBase="/organization/tickets" suffix={bucket === 'archives' ? '?archive=1' : ''} />
      : view === 'cards' ? <div className="org-grid">{items.map((item) => <Tile key={item.id} ticket={item} archive={bucket === 'archives'} agentName={item.assigned_to == null ? undefined : names.get(item.assigned_to)} />)}</div>
      : <><p>{t('pageScope')}</p><div className="org-kanban">{statuses.map((status) => <div key={status} data-status={status}><Panel title={labels(`status.${status}`) + ' · ' + items.filter((item) => item.status === status).length}>
        {items.filter((item) => item.status === status).map((item) => <Tile key={item.id} ticket={item} archive={bucket === 'archives'} agentName={item.assigned_to == null ? undefined : names.get(item.assigned_to)} />)}
      </Panel></div>)}</div></>}
    <Pager page={page + 1} count={items.length} previous={page ? () => setPage(page - 1) : undefined}
      next={(data.data?.length ?? 0) > 10 ? () => setPage(page + 1) : undefined} />
  </>
}

function Tile({ ticket, archive, agentName }: { ticket: Ticket; archive: boolean; agentName?: string }) {
  const { t } = useTranslation('organization')
  return <article className="org-ticket-tile">
    <small>{ticketReference(ticket.id)}</small>
    <Link to={'/organization/tickets/' + ticket.id + (archive ? '?archive=1' : '')}>{ticket.subject}</Link>
    <p>{ticket.assigned_to ? agentName ?? t('agentId', { id: ticket.assigned_to }) : t('unassigned')}</p>
    <div className="org-actions"><StatusBadge status={ticket.status} /><PriorityBadge urgency={ticket.urgency} /></div>
  </article>
}

export function TicketDetail() {
  const { ticketId } = useParams()
  const [search] = useSearchParams()
  const id = Number(ticketId)
  return Number.isSafeInteger(id) && id > 0 ? <Detail key={id} id={id} archive={search.get('archive') === '1'} /> : <Empty />
}

function Detail({ id, archive }: { id: number; archive: boolean }) {
  const { t } = useTranslation('organization')
  const path = '/tickets/' + id
  const read = useRead<Ticket>(path)
  const processing = useRead<Processing>(path + '/processing')
  const drafts = useRead<Answer[]>(path + '/answers', { limit: 10 })
  const members = useMemberProfiles()
  const [cursors, setCursors] = useState([0])
  const events = useRead<CursorPage<Event>>(path + '/events', { limit: 10, cursor: cursors.at(-1) })
  const record = useRecordLabel()
  const date = useDate()
  const write = useWrite()
  const [archiveState, setArchiveState] = useState(archive)
  const [assignmentOpen, setAssignmentOpen] = useState(false)
  if (read.error) return <QueryError error={read.error} retry={read.refetch} />
  if (!read.data) return <LoadingSpinner />
  const ticket = read.data
  const active = ticket.status === 'pending' || ticket.status === 'in_progress'
  return <>
    <Link className="org-back" to="/organization/tickets"><ArrowLeft size={16} />{t('tickets')}</Link>
    <header className="org-heading"><div><p>{ticketReference(id)} · {date(ticket.updated_at)}</p><h1>{ticket.subject}</h1></div>
      <div className="org-actions"><StatusBadge status={ticket.status} /><PriorityBadge urgency={ticket.urgency} /></div></header>
    {write.error && <QueryError error={write.error} />}{write.isSuccess && <p role="status">{t('saved')}</p>}
    <div className="org-grid">
      <Panel title={t('request')}><strong>{ticket.requester_name} · {ticket.requester_email}</strong><p className="org-text">{ticket.description}</p>
        <p>{[ticket.channel, ticket.language, ticket.category, ticket.intent].filter(Boolean).join(' · ')}</p>
      </Panel>
      <Panel title={t('assignment')}>
        <p>{ticket.assigned_to ? members.data?.find((member) => member.user_id === ticket.assigned_to)?.full_name ?? t('agentId', { id: ticket.assigned_to }) : t('unassigned')}</p>
        {members.error && <QueryError error={members.error} retry={members.refetch} />}
        {active && <Dialog open={assignmentOpen} onOpenChange={setAssignmentOpen}>
          <DialogTrigger asChild><Button disabled={!members.data?.some((item) => item.role === 'member' && item.is_active && item.account_active &&
            !item.quota_suspended && item.user_id !== ticket.assigned_to)}>{t('assign')}</Button></DialogTrigger>
          <DialogContent><DialogTitle>{t('assign')}</DialogTitle><DialogDescription>{ticketReference(id)} · {ticket.subject}</DialogDescription>
          <form key={ticket.business_version} className="org-form" onSubmit={(event) => {
          event.preventDefault()
          const user = Number(new FormData(event.currentTarget).get('agent'))
          if (user && user !== ticket.assigned_to) write.mutate({ url: path + '/assign', method: 'PATCH', data: { assigned_to: user }, version: ticket.business_version }, {
            onSuccess: () => setAssignmentOpen(false),
          })
        }}>
          <label>{t('assignee')}<select name="agent" required defaultValue=""><option value="">{t('choose')}</option>
            {members.data?.filter((item) => item.role === 'member' && item.is_active && item.account_active && !item.quota_suspended && item.user_id !== ticket.assigned_to)
              .map((item) => <option value={item.user_id} key={item.id}>{item.full_name}</option>)}</select></label>
          <Button type="submit" disabled={write.isPending}>{t('assign')}</Button>
          {write.error && <QueryError error={write.error} />}
        </form></DialogContent></Dialog>}
        {archiveState && <Button disabled={write.isPending} onClick={() => write.mutate({
          url: path + '/restore', method: 'PATCH', version: ticket.business_version,
        }, { onSuccess: () => setArchiveState(false) })}>{t('restore')}</Button>}
        {!archiveState && ticket.status === 'resolved' && <Button variant="outline" disabled={write.isPending}
          onClick={() => write.mutate({ url: path + '/status', method: 'PATCH', version: ticket.business_version, data: { status: 'closed' } })}>{t('close')}</Button>}
        {!archiveState && ['closed', 'resolved'].includes(ticket.status) && <form key={ticket.business_version} className="org-form" onSubmit={(event) => {
          event.preventDefault()
          const reason = String(new FormData(event.currentTarget).get('reason') ?? '').trim()
          if (!reason) return
          if ((event.nativeEvent as SubmitEvent).submitter?.getAttribute('value') === 'archive') {
            write.mutate({ url: path, method: 'DELETE', params: { reason }, version: ticket.business_version }, {
              onSuccess: () => setArchiveState(true),
            })
          } else {
            write.mutate({ url: path + '/status', method: 'PATCH', data: { status: 'in_progress', reason }, version: ticket.business_version })
          }
        }}>
          <label>{t('reason')}<Input name="reason" required maxLength={1000} /></label>
          <div className="org-actions"><Button type="submit" variant="outline" disabled={write.isPending}>{t('reopen')}</Button>
            {ticket.status === 'closed' && <Button type="submit" value="archive" variant="outline" disabled={write.isPending}>{t('archive')}</Button>}</div>
        </form>}
      </Panel>
      <Panel title={t('ai-activity')}>
        {processing.error && <QueryError error={processing.error} retry={processing.refetch} />}
        {processing.data && <p>{[processing.data.stage, processing.data.state, processing.data.result]
          .filter((value): value is string => Boolean(value)).map(record).join(' · ')}</p>}
        {ticket.classification_status && <p>{t('classificationStep')} · {record(ticket.classification_status)}</p>}
        {drafts.data?.find((answer) => answer.origin === 'ai' && answer.model_name)?.model_name && <p>
          {t('generationStep')} · {drafts.data.find((answer) => answer.origin === 'ai' && answer.model_name)?.model_name}</p>}
        {active && processing.data?.state === 'failed' && <Button variant="outline" disabled={write.isPending}
          onClick={() => write.mutate({ url: path + '/processing/retry', version: ticket.business_version })}>{t('retry')}</Button>}
        {ticket.final_response && <><h3>{t('published')}</h3><p className="org-text">{ticket.final_response}</p></>}
      </Panel>
      <Panel title={t('history')}>
        {events.error && <QueryError error={events.error} retry={events.refetch} />}{events.isPending && <LoadingSpinner />}
        <ul className="agent-timeline">{events.data?.items.map((item) => <li key={item.id}><TimelineMark kind={item.kind} />
          {record(item.kind)} · {date(item.at)}</li>)}</ul>
        <Pager page={cursors.length} count={events.data?.items.length ?? 0} previous={cursors.length > 1 ? () => setCursors(cursors.slice(0, -1)) : undefined}
          next={events.data?.next_cursor != null ? () => setCursors([...cursors, events.data!.next_cursor!]) : undefined} />
      </Panel>
    </div>
  </>
}

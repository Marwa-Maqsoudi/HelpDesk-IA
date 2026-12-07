import { PageHeader } from '@/components/common/PageHeader'
import { Columns3, LayoutGrid, List, Search } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { ticketReference, useAgent, useDate, priorities, statuses } from './hooks'
import { useQuery } from '@tanstack/react-query'
import { Link, useSearchParams } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { LoadingSpinner } from '@/components/common/LoadingSpinner'
import { PriorityBadge } from '@/components/common/PriorityBadge'
import { StatusBadge } from '@/components/common/StatusBadge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { agentKey, agentRequest, type Ticket } from './api'
import { TicketTable } from './TicketTable'
import { Empty, Pager, Panel, QueryError } from './shared'

const size = 10
const views = ['list', 'cards', 'kanban'] as const
const viewIcons = { list: List, cards: LayoutGrid, kanban: Columns3 }
const fields = ['search', 'category', 'language', 'channel', 'status', 'urgency'] as const

export function TicketList() {
  const { t } = useTranslation('agent')
  const { t: labels } = useTranslation('tickets')
  const [url, setUrl] = useSearchParams()
  const [filters, setFilters] = useState<Partial<Record<typeof fields[number], string>>>({})
  const [search, setSearch] = useState('')
  const searchTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined)
  useEffect(() => () => clearTimeout(searchTimer.current), [])
  const scope = useAgent()
  const view = views.find((value) => value === url.get('view')) ?? 'list'
  const rawPage = Number(url.get('page'))
  const page = Number.isSafeInteger(rawPage) && rawPage > 0 && rawPage < 1_000_000 ? rawPage : 0
  const query = useQuery({
    queryKey: [...agentKey(scope), 'tickets', filters, page],
    queryFn: ({ signal }) => agentRequest<Ticket[]>(scope, 'GET', '/tickets/', {
      signal, params: { ...filters, skip: page * size, limit: size + 1 },
    }),
  })
  const visible = query.data?.slice(0, size) ?? []
  function update(key: string, value: string) {
    const next = new URLSearchParams(url)
    if (value) next.set(key, value)
    else next.delete(key)
    setUrl(next)
  }
  function setFilter(key: typeof fields[number], value: string) {
    if ((filters[key] ?? '') === value) return
    setFilters((current) => ({ ...current, [key]: value || undefined }))
    update('page', '')
  }

  return <>
    <PageHeader variant="workspace" title={t('tickets')} description={t('assignedOnly')}
      actions={<Button variant="outline" disabled={query.isFetching} onClick={() => void query.refetch()}>{t('refresh')}</Button>} />
    <div className="agent-filter-toolbar">
      <label className="agent-filter-search">{t('search')}
        <div className="agent-field-icon"><Search size={16} /><Input value={search} placeholder={t('searchTickets')} maxLength={100} onChange={(event) => {
          const value = event.target.value
          setSearch(value)
          if (page) update('page', '')
          clearTimeout(searchTimer.current)
          searchTimer.current = setTimeout(() => {
            setFilters((current) => ({ ...current, search: value.trim() || undefined }))
          }, 350)
        }} /></div>
      </label>
      {fields.filter((key) => key !== 'search').map((key) => {
        const label = key === 'urgency' ? t('priority') : t(key)
        const options = key === 'channel' ? [['form', t('channelForm')], ['api', 'API'], ['email', t('channelEmail')]]
          : key === 'status' ? statuses.map((value) => [value, labels(`status.${value}`)])
          : key === 'urgency' ? priorities.map((value) => [value, labels(`urgency.${value}`)]) : null
        return <label key={key}>{label}{options
          ? <select name={key} value={filters[key] ?? ''} onChange={(event) => setFilter(key, event.target.value)}>
            <option value="">{t('all')}</option>{options.map(([value, title]) => <option key={value} value={value}>{title}</option>)}
          </select>
          : <Input name={key} key={filters[key] ?? ''} maxLength={100} defaultValue={filters[key]}
            placeholder={t('all')} onBlur={(event) => setFilter(key, event.target.value.trim())}
            onKeyDown={(event) => { if (event.key === 'Enter') event.currentTarget.blur() }} />}
        </label>
      })}
      <div className="agent-filter-summary"><span aria-live="polite">{t('activeFilters', { count: Object.values(filters).filter(Boolean).length })}</span>
        <Button variant="ghost" onClick={() => { clearTimeout(searchTimer.current); setSearch(''); setFilters({}); setUrl({ view }) }}>{t('reset')}</Button>
      </div>
    </div>
    <div className="agent-view-switch" role="group" aria-label={t('view')}>
      {views.map((value) => { const Icon = viewIcons[value]; return <Button key={value} variant={view === value ? 'primary' : 'outline'} aria-pressed={view === value}
        onClick={() => update('view', value)}><Icon />{t(value)}</Button> })}
    </div>
    {query.isError ? <QueryError error={query.error} retry={query.refetch} /> : !query.data ? <LoadingSpinner /> : !visible.length ? <Empty />
      : view === 'list' ? <TicketTable tickets={visible} />
      : view === 'cards' ? <div className="agent-cards">{visible.map((ticket) => <TicketCard key={ticket.id} ticket={ticket} />)}</div>
      : <><p>{t('pageOnly')}</p><div className="agent-kanban">{statuses.map((status) => <Panel key={status} title={labels(`status.${status}`)}>
        {!visible.some((ticket) => ticket.status === status) && <p className="agent-empty-column">{t('empty')}</p>}<span className="agent-column-count">{visible.filter((ticket) => ticket.status === status).length}</span>{visible.filter((ticket) => ticket.status === status).map((ticket) => <TicketCard key={ticket.id} ticket={ticket} />)}
      </Panel>)}</div></>}
    <Pager page={page + 1} count={visible.length} previous={page ? () => update('page', String(page - 1)) : undefined}
      next={(query.data?.length ?? 0) > size ? () => update('page', String(page + 1)) : undefined} />
  </>
}

function TicketCard({ ticket }: { ticket: Ticket }) {
  const date = useDate()
  return <article className="agent-panel">
    <Link className="agent-link" to={`/agent/tickets/${ticket.id}`}>{ticket.subject}</Link><p className="agent-reference">{ticketReference(ticket.id)}</p>
    <p>{[ticket.category, ticket.language, date(ticket.updated_at)].filter(Boolean).join(' · ')}</p><div className="agent-inline"><StatusBadge status={ticket.status} /><PriorityBadge urgency={ticket.urgency} /></div>
  </article>
}

import { PageHeader } from '@/components/common/PageHeader'
import { WorkspaceSkeleton } from '@/components/common/WorkspaceSkeleton'
import { HeroStaticFallback } from '@/features/landing/components/HeroStaticFallback'
import { useAgent, priorities, statuses } from './hooks'
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Activity, CalendarDays, CheckCircle2, Clock, Layers3, LoaderCircle, PieChart as PieIcon, Sparkles, Ticket as TicketIcon } from 'lucide-react'
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, LabelList, Legend, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { StatCard } from '@/components/common/StatCard'
import { TicketTable } from './TicketTable'
import { PriorityBadge } from '@/components/common/PriorityBadge'
import { useAuthStore } from '@/stores/authStore'
import { agentKey, agentRequest, type Statistics, type Ticket } from './api'
import { Panel, QueryError } from './shared'

const statusColors = ['#FBBF24', '#2563EB', '#22C55E', '#64748B']

export function Dashboard() {
  const { t, i18n } = useTranslation('agent')
  const { t: labels } = useTranslation('tickets')
  const scope = useAgent()
  const profile = useAuthStore((s) => s.session?.profile.full_name)
  const [days, setDays] = useState(7)
  const end = new Date()
  end.setUTCDate(end.getUTCDate() + 1)
  const start = new Date(end)
  start.setUTCDate(end.getUTCDate() - days)
  const range = { start: start.toISOString().slice(0, 10), end: end.toISOString().slice(0, 10) }
  const stats = useQuery({
    queryKey: [...agentKey(scope), 'statistics', range],
    queryFn: ({ signal }) => agentRequest<Statistics>(scope, 'GET', '/me/ticket-statistics', { signal, params: range }),
  })
  const recent = useQuery({
    queryKey: [...agentKey(scope), 'tickets', 'recent'],
    queryFn: ({ signal }) => agentRequest<Ticket[]>(scope, 'GET', '/tickets/', { signal, params: { limit: 5 } }),
  })
  const counts = stats.data?.operational_tickets
  const series = stats.data?.advanced?.timeline ?? []
  const decisions = stats.data?.advanced?.ai
  const distribution = statuses.map((status, index) => ({ name: labels(`status.${status}`), value: counts?.by_status[status] ?? 0, color: statusColors[index] }))
  const percent = (value: number) => new Intl.NumberFormat(i18n.language, { style: 'percent', maximumFractionDigits: 1 }).format(counts?.total ? value / counts.total : 0)
  const copilot = decisions && (['accepted', 'corrected', 'rejected'] as const).map((key) => ({ name: t(key), value: decisions[key] }))
  return <>
    <PageHeader variant="workspace" leading={<div className="agent-robot"><HeroStaticFallback /></div>}
      title={t('welcome', { name: profile ?? '' })} description={t('overview')}
      actions={<label className="agent-period"><CalendarDays size={17} /><select aria-label={t('period')} value={days} onChange={(e) => setDays(Number(e.target.value))}>
        {[7, 30, 90].map((value) => <option value={value} key={value}>{t('days', { count: value })}</option>)}
      </select></label>} />
    {stats.isError ? <QueryError error={stats.error} retry={stats.refetch} /> : !counts ? <WorkspaceSkeleton kind="dashboard" /> : <>
      <p>{t('dashboardScope')}</p><div className="agent-metrics">
        <StatCard label={t('assigned')} value={counts.total} icon={<TicketIcon />} />
        <StatCard label={labels('status.pending')} value={counts.by_status.pending ?? 0} icon={<Clock />} />
        <StatCard label={labels('status.in_progress')} value={counts.by_status.in_progress ?? 0} icon={<LoaderCircle />} />
        <StatCard label={labels('status.resolved')} value={counts.by_status.resolved ?? 0} icon={<CheckCircle2 />} />
      </div>
      <div className="agent-chart-grid">
        <Panel title={t('ticketActivity')} icon={<Activity />}>{stats.data?.advanced ? <>
          <Chart><AreaChart data={series}><defs>
            <linearGradient id="agent-received-fill" x1="0" y1="0" x2="0" y2="1"><stop stopColor="#287CFF" stopOpacity=".36" /><stop offset="1" stopColor="#287CFF" stopOpacity=".03" /></linearGradient>
            <linearGradient id="agent-resolved-fill" x1="0" y1="0" x2="0" y2="1"><stop stopColor="#F22967" stopOpacity=".32" /><stop offset="1" stopColor="#F22967" stopOpacity=".04" /></linearGradient>
          </defs><CartesianGrid stroke="var(--agent-border)" vertical={false} /><XAxis tick={{ fill: 'var(--muted-foreground)' }} dataKey="day" tickFormatter={(day: string) => day.slice(5)} /><YAxis tick={{ fill: 'var(--muted-foreground)' }} allowDecimals={false} />
            <Tooltip cursor={{ fill: 'var(--agent-chart-hover)', stroke: 'var(--agent-border)' }} contentStyle={{ background: 'var(--agent-surface)', borderColor: 'var(--agent-border)', color: 'var(--foreground)' }} itemStyle={{ color: 'var(--foreground)' }} /><Legend /><Area dataKey="received" name={t('received')} stroke="#287CFF" fill="url(#agent-received-fill)" strokeWidth={2} dot={{ r: 2 }} isAnimationActive={false} />
            <Area dataKey="resolved" name={labels('status.resolved')} stroke="#F22967" fill="url(#agent-resolved-fill)" strokeWidth={2} dot={{ r: 2 }} isAnimationActive={false} />
          </AreaChart></Chart>
          <div className="sr-only"><h3>{t('chartData')}</h3><ul>{series.map((day) => <li key={day.day}>{day.day} · {t('received')} {day.received} · {labels('status.resolved')} {day.resolved}</li>)}</ul></div>
        </> : <p>{t('proOnly')}</p>}</Panel>
        <Panel title={t('distribution')} icon={<PieIcon />}><div className="agent-distribution">
          {counts.total > 0 && <div className="agent-donut"><Chart><PieChart><Pie data={distribution} dataKey="value" innerRadius="62%" outerRadius="86%" isAnimationActive={false}>
            {distribution.map((entry) => <Cell key={entry.name} fill={entry.color} />)}
          </Pie><Tooltip cursor={{ fill: 'var(--agent-chart-hover)', stroke: 'var(--agent-border)' }} contentStyle={{ background: 'var(--agent-surface)', borderColor: 'var(--agent-border)', color: 'var(--foreground)' }} itemStyle={{ color: 'var(--foreground)' }} /></PieChart></Chart><strong className="agent-donut-total">{counts.total}</strong></div>}
          <ul>{distribution.map(({ name, value, color }) => <li key={name}><span className="agent-dot" style={{ background: color }} />{name}<strong>{value}</strong><span>{percent(value)}</span></li>)}</ul>
        </div></Panel>
        <Panel title={t('priorities')} icon={<Layers3 />}><ul className="agent-priorities">{priorities.map((priority) => <li key={priority} data-priority={priority}>
          <PriorityBadge urgency={priority} /><progress aria-label={labels(`urgency.${priority}`)} max={Math.max(1, counts.total)} value={counts.by_urgency[priority] ?? 0} />
          <strong>{counts.by_urgency[priority] ?? 0}</strong><span>{percent(counts.by_urgency[priority] ?? 0)}</span>
        </li>)}</ul></Panel>
        <Panel title={t('copilotOverview')} icon={<Sparkles />}><p>{t('copilotSubtitle')}</p>{copilot ? <>
          <Chart><BarChart data={copilot} margin={{ top: 16 }}><CartesianGrid stroke="var(--agent-border)" vertical={false} /><XAxis tick={{ fill: 'var(--muted-foreground)' }} dataKey="name" /><YAxis tick={{ fill: 'var(--muted-foreground)' }} allowDecimals={false} /><Tooltip cursor={{ fill: 'var(--agent-chart-hover)', stroke: 'var(--agent-border)' }} contentStyle={{ background: 'var(--agent-surface)', borderColor: 'var(--agent-border)', color: 'var(--foreground)' }} itemStyle={{ color: 'var(--foreground)' }} />
            <Bar dataKey="value" name={t('decisions')} fill="var(--chart-1)" radius={[5, 5, 0, 0]} isAnimationActive={false}>{copilot.map(({ name }, index) => <Cell key={name} fill={['#16A34A', '#2563EB', '#EF4444'][index]} />)}<LabelList position="top" fill="currentColor" /></Bar>
          </BarChart></Chart>
          <ul className="sr-only">{copilot.map(({ name, value }) => <li key={name}>{name} <strong>{value}</strong></li>)}</ul>
        </> : <p>{t('proOnly')}</p>}</Panel>
      </div>
    </>}
    <Panel title={t('recent')} icon={<TicketIcon />} action={<Link className="agent-link" to="/agent/tickets">{t('allTickets')} →</Link>}>
      {recent.isError ? <QueryError error={recent.error} retry={recent.refetch} /> : recent.data ? <TicketTable tickets={recent.data} /> : <WorkspaceSkeleton kind="table" />}
    </Panel>
  </>
}

function Chart({ children }: { children: React.ReactElement }) {
  return <div className="agent-chart" aria-hidden="true"><ResponsiveContainer width="100%" height="100%">{children}</ResponsiveContainer></div>
}

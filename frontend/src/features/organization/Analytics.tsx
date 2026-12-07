import { PageHeader } from '@/components/common/PageHeader'
import { WorkspaceSkeleton } from '@/components/common/WorkspaceSkeleton'
import { ProfileIdentity } from '@/components/common/ProfileIdentity'
import { lazy, Suspense, useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { ArrowRight, CalendarDays, ChevronRight, Clock, Download, Timer, Inbox, Ticket as TicketIcon, UserRoundX, Users } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { Button } from '@/components/ui/button'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Empty, Pager, Panel, QueryError } from '@/features/agent/shared'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { StatusBadge } from '@/components/common/StatusBadge'
import { PriorityBadge } from '@/components/common/PriorityBadge'
import { Metric } from './Metric'
import { ticketReference, useDate, useRecordLabel } from '@/features/agent/hooks'
import { download, orgPath, request, useMemberProfiles, useOrganization, useRead, utcWindow, type Stats, type Usage } from './api'

const DashboardCharts = lazy(() => import('./DashboardCharts'))

export function QuotaCards({ usage, embedded = false }: { usage: Usage; embedded?: boolean }) {
  const { t } = useTranslation('organization')
  const record = useRecordLabel()
  const meters = <>
    <div className="org-quota">{(['tickets', 'documents', 'admins', 'agents'] as const).map((key) => {
      const item = usage[key]
      const used = 'used' in item ? item.used : item.operational
      const ratio = item.limit ? used / item.limit : 0
      return <div key={key} data-level={ratio >= 1 ? 'limit' : ratio >= .8 ? 'warning' : 'normal'}>
        <strong>{t(key)}</strong><span>{used} / {item.limit}</span>
        <progress aria-label={t(key)} max={Math.max(1, item.limit)} value={used} />
        {'suspended' in item && item.suspended > 0 && <p>{t('suspended')} · {item.suspended}</p>}
      </div>
    })}</div>
    {usage.required_actions.length > 0 && <p>{t('quotaActions')} · {usage.required_actions.map(record).join(' · ')}</p>}
  </>
  return embedded ? meters : <Panel title={t('usage')}>{meters}</Panel>
}

export function Dashboard() { return <AnalyticsView overview /> }
export function Analytics() { return <AnalyticsView /> }

function AnalyticsView({ overview = false }: { overview?: boolean }) {
  const scope = useOrganization()
  const { t } = useTranslation('organization')
  const { t: labels } = useTranslation('tickets')
  const [days, setDays] = useState(30)
  const [custom, setCustom] = useState(utcWindow(30))
  const [customError, setCustomError] = useState(false)
  const period = days ? utcWindow(days) : custom
  const based = orgPath(scope.org)
  const stats = useRead<Stats>(based + '/statistics', overview ? { ...period, limit: 7 } : period)
  const profiles = useMemberProfiles(overview)
  const date = useDate()
  const exporting = useMutation({
    mutationFn: (format: 'csv' | 'pdf') => request<Blob>(scope, 'GET', based + '/exports/' + format, { file: true, params: period }),
    onSuccess: (blob, format) => download(blob, 'helpdesk-statistics.' + format),
  })
  const result = stats.data
  const advanced = result?.advanced
  const recent = (result?.recent_tickets ?? []).slice(0, 7)
  const members = new Map(profiles.data?.map((member) => [member.user_id, member]))
  return <>
    <PageHeader variant={overview ? "standard" : "workspace"} className={overview ? "org-hero" : "org-report-heading"}
      title={t(overview ? 'organizationOverview' : 'analytics')}
      description={overview ? scope.name + ' · ' + t('dashboardIntro') : t('periodHelp')}
      actions={<div className="org-actions"><label className="org-period"><CalendarDays size={18} /><select aria-label={t('period')} value={days} onChange={(e) => setDays(Number(e.target.value))}>
        {[7, 30, 90].map((day) => <option value={day} key={day}>{t('days', { count: day })}</option>)}
        {!overview && <option value={0}>{t('customPeriod')}</option>}
      </select></label>
      {!overview && result?.plan === 'pro' && (['csv', 'pdf'] as const).map((format) => <Button variant="outline" key={format}
        disabled={exporting.isPending} onClick={() => exporting.mutate(format)}><Download />{t('exportFormat', { format: format.toUpperCase() })}</Button>)}</div>} />
    {!overview && exporting.error && <QueryError error={exporting.error} />}
    {!overview && days === 0 && <form className="org-actions org-filters" onSubmit={(event) => {
      event.preventDefault()
      const values = new FormData(event.currentTarget)
      const start = String(values.get('start') ?? '')
      const end = String(values.get('end') ?? '')
      const span = (Date.parse(end) - Date.parse(start)) / 86_400_000
      const valid = Number.isInteger(span) && span >= 1 && span <= 366
      setCustomError(!valid)
      if (valid) setCustom({ start, end })
    }}>
      <label>{t('start')}<input name="start" type="date" defaultValue={custom.start} required /></label>
      <label>{t('exclusiveEnd')}<input name="end" type="date" defaultValue={custom.end} required /></label>
      <Button type="submit">{t('apply')}</Button>
      {customError && <p role="alert">{t('invalidPeriod')}</p>}
    </form>}
    {stats.isPending && <WorkspaceSkeleton kind="dashboard" />}{stats.error && <QueryError error={stats.error} retry={stats.refetch} />}
    {result && <>
      <div className="org-metrics">
        <Metric label={t('operational')} value={result.operational_tickets.total} icon={TicketIcon} tone="blue" />
        <Metric label={t('unassignedTickets')} value={result.operational_tickets.unassigned} icon={UserRoundX} tone="red" />
        <Metric label={t('received')} value={result.tickets.total} icon={Inbox} tone="purple" />
        <Metric label={t('teamMembers')} value={result.operational_members} icon={Users} tone="green" />
      </div>
      {overview ? <>
        <Suspense fallback={<WorkspaceSkeleton kind="chart" />}><DashboardCharts stats={result} /></Suspense>
        {profiles.error && <QueryError error={profiles.error} retry={profiles.refetch} />}
        {advanced && <Workload stats={result} dashboard />}
        <QuotaCards usage={result.usage} />
        <Panel title={t('recent')} action={<Link className="org-inline-link" to="/organization/tickets">{t('viewAllTickets')} <ArrowRight size={16} /></Link>}>
          {recent.length === 0 ? <Empty /> : <Table className="org-data-table org-recent-table"><TableHeader><TableRow>
            {(['reference', 'subject', 'assignee', 'status', 'priority', 'dateLabel', 'openTicket'] as const).map((key) => <TableHead key={key}>{key === 'openTicket' ? <span className="sr-only">{t(key)}</span> : t(key)}</TableHead>)}
          </TableRow></TableHeader><TableBody>{recent.map((item) => {
            const path = '/organization/tickets/' + item.id
            const agent = item.assigned_to == null ? undefined : members.get(item.assigned_to)
            return <TableRow key={item.id}>
              <TableCell><Link className="org-inline-link" to={path}>{ticketReference(item.id)}</Link></TableCell>
              <TableCell><Link to={path} className="block">{item.subject}</Link></TableCell>
              <TableCell>{item.assigned_to == null ? t('unassigned') : <ProfileIdentity name={agent?.full_name ?? t('agentId', { id: item.assigned_to })} initials={Boolean(agent)} />}</TableCell>
              <TableCell><StatusBadge status={item.status} /></TableCell>
              <TableCell><PriorityBadge urgency={item.urgency} /></TableCell>
              <TableCell><time dateTime={item.updated_at ?? item.created_at}>{date(item.updated_at ?? item.created_at)}</time></TableCell>
              <TableCell><Link className="org-inline-link" to={path} aria-label={t('openTicket') + ' ' + ticketReference(item.id)}><ChevronRight size={18} /></Link></TableCell>
            </TableRow>
          })}</TableBody></Table>}
        </Panel>
      </> : <Tabs defaultValue="overview">
        <TabsList className="org-report-tabs" aria-label={t('analytics')}>
          <TabsTrigger value="overview">{t('reportOverview')}</TabsTrigger>
          <TabsTrigger value="tickets">{t('ticketAnalysis')}</TabsTrigger>
          <TabsTrigger value="team">{t('teamPerformance')}</TabsTrigger>
          <TabsTrigger value="ai">{t('aiPerformance')}</TabsTrigger>
        </TabsList>
        <TabsContent value="overview" className="org-stack">
          {advanced ? <>
            <div className="org-grid">
              <Metric tone="blue" icon={Clock} label={t('averageResolutionTime')} value={advanced.resolution.average_seconds === null
                ? t('unavailableMetric') : t('durationMinutes', { count: Math.round(advanced.resolution.average_seconds / 60) })} />
              <Metric tone="purple" icon={Timer} label={t('resolutionSamples')} value={advanced.resolution.samples} />
            </div>
            <Suspense fallback={<WorkspaceSkeleton kind="chart" />}><DashboardCharts stats={result} view="timeline" /></Suspense>
          </> : <p>{t('proOnly')}</p>}
        </TabsContent>
        <TabsContent key={period.start + period.end} value="tickets" className="org-grid org-report-grid">
          <Suspense fallback={<WorkspaceSkeleton kind="chart" />}><DashboardCharts stats={result} view="status" /></Suspense>
          {advanced && <>
            <Breakdown title={t('category')} rows={Object.entries(advanced.by_category).map(([key, n]) => [t(`categories.${key}`, { defaultValue: key }), n])} />
            <Breakdown title={t('language')} rows={Object.entries(advanced.by_language).map(([key, n]) =>
              [key === 'en' ? t('english') : key === 'fr' ? t('french') : key, n])} />
            <Breakdown title={t('priority')} rows={Object.entries(advanced.by_urgency).map(([key, n]) =>
              [labels(`urgency.${key}`, { defaultValue: key }), n, key])} />
          </>}
        </TabsContent>
        <TabsContent value="team">{advanced ? <Workload key={period.start + period.end} stats={result} /> : <p>{t('proOnly')}</p>}</TabsContent>
        <TabsContent value="ai">{advanced ? <Suspense fallback={<WorkspaceSkeleton kind="chart" />}><DashboardCharts stats={result} view="decisions" /></Suspense>
          : <p>{t('proOnly')}</p>}</TabsContent>
      </Tabs>}
    </>}
  </>
}

function Breakdown({ title, rows }: { title: string; rows: [string, number, string?][] }) {
  const { t } = useTranslation('organization')
  const [page, setPage] = useState(0)
  const current = Math.min(page, Math.max(0, Math.ceil(rows.length / 10) - 1))
  const visible = rows.slice(current * 10, current * 10 + 10)
  const total = rows.reduce((sum, [, count]) => sum + count, 0)
  const percent = new Intl.NumberFormat(t('localeCode'), { style: 'percent', maximumFractionDigits: 1 })
  return <Panel title={title}>{total === 0 ? <Empty /> : <dl className="org-breakdown org-report-bars">{visible.map(([label, n, priority]) =>
    <div key={label} data-priority={priority}><dt>{label}</dt><dd>{n} · {percent.format(n / total)}</dd>
      <progress aria-label={label} value={n} max={total} /></div>)}</dl>}
    <Pager page={current + 1} count={visible.length} total={rows.length} onPage={(selected) => setPage(selected - 1)}
      previous={current ? () => setPage(current - 1) : undefined} next={rows.length > (current + 1) * 10 ? () => setPage(current + 1) : undefined} />
  </Panel>
}

export function Workload({ stats, dashboard = false }: { stats: Stats; dashboard?: boolean }) {
  const { t } = useTranslation('organization')
  const profiles = useMemberProfiles(Boolean(stats.advanced))
  const byId = new Map(profiles.data?.map((member) => [member.user_id, member]))
  const rows = stats.advanced?.agent_load ?? []
  const [page, setPage] = useState(0)
  const current = Math.min(page, Math.max(0, Math.ceil(rows.length / 10) - 1))
  const visible = rows.slice(current * 10, current * 10 + 10)
  const max = Math.max(1, ...rows.map((agent) => agent.active_tickets))
  return <Panel title={t('workload')} action={dashboard && <Link className="org-inline-link" to="/organization/team?tab=workload">{t('viewTeam')} <ArrowRight size={16} /></Link>}>
    <p>{t('unassigned')} · {stats.operational_tickets.unassigned}</p>
    {!stats.advanced ? <p>{t('proOnly')}</p> : rows.length === 0 ? <Empty /> : <>
      {profiles.error && !dashboard && <QueryError error={profiles.error} retry={profiles.refetch} />}
      <Table className="org-data-table"><TableHeader><TableRow>
        {(['member', 'activeTickets', 'workload', 'resolved'] as const).map((key) => <TableHead key={key}>{t(key)}</TableHead>)}
      </TableRow></TableHeader><TableBody>{visible.map((agent) => {
        const profile = byId.get(agent.agent_id)
        return <TableRow key={agent.agent_id}>
          <TableCell><ProfileIdentity name={profile?.full_name ?? t('agentId', { id: agent.agent_id })} initials={Boolean(profile)} /></TableCell>
          <TableCell className="tabular-nums">{agent.active_tickets}</TableCell>
          <TableCell><progress className="org-load org-workload-meter" max={max} value={agent.active_tickets} aria-label={t('activeTickets')} /></TableCell>
          <TableCell className="tabular-nums">{agent.resolved_tickets}</TableCell>
        </TableRow>
      })}</TableBody></Table>
      <Pager dashboard={dashboard} page={current + 1} count={visible.length} total={rows.length} onPage={(selected) => setPage(selected - 1)}
        previous={current ? () => setPage(current - 1) : undefined} next={rows.length > (current + 1) * 10 ? () => setPage(current + 1) : undefined} />
    </>}
  </Panel>
}

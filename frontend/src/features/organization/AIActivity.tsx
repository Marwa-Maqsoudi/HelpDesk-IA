import { useState } from 'react'
import { useQueries } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { ArrowRight, BrainCircuit, BookSearch, FilePenLine, ShieldCheck, Sparkles, CircleX, FileX, CircleMinus } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Badge } from '@/components/ui/badge'
import { ProfileIdentity } from '@/components/common/ProfileIdentity'
import { Metric } from './Metric'
import { LoadingSpinner } from '@/components/common/LoadingSpinner'
import { Empty, Pager, Panel, QueryError } from '@/features/agent/shared'
import { ticketReference, useRecordLabel } from '@/features/agent/hooks'
import type { Processing } from '@/features/agent/api'
import { orgKey, orgPath, request, useMemberProfiles, useOrganization, useRead, type Stats, type Ticket } from './api'

const pipeline = [['classificationStep', BrainCircuit], ['retrievalStep', BookSearch], ['generationStep', FilePenLine], ['reviewStep', ShieldCheck]] as const
const metrics = [['generated', Sparkles, 'blue'], ['abstentions', CircleMinus, 'gold'], ['failed_attempts', CircleX, 'red'], ['exhausted_runs', FileX, 'deep-red']] as const

export function AIActivity() {
  const { t } = useTranslation('organization')
  const scope = useOrganization()
  const record = useRecordLabel()
  const profiles = useMemberProfiles()
  const agents = new Map(profiles.data?.map((member) => [member.user_id, member.full_name]))
  const stats = useRead<Stats>(orgPath(scope.org) + '/statistics')
  const [page, setPage] = useState(0)
  const tickets = useRead<Ticket[]>('/tickets/', { skip: page * 10, limit: 11 })
  const rows = tickets.data?.slice(0, 10) ?? []
  const stages = useQueries({ queries: rows.map((ticket) => ({
    queryKey: [...orgKey(scope), '/tickets/' + ticket.id + '/processing', undefined],
    queryFn: ({ signal }: { signal: AbortSignal }) => request<Processing>(scope, 'GET', '/tickets/' + ticket.id + '/processing', { signal }),
    refetchInterval: (query: { state: { data?: Processing } }) => ['queued', 'classifying', 'retrieving', 'generating'].includes(query.state.data?.state ?? '') ? 8000 : false,
  })) })
  const ai = stats.data?.advanced?.ai
  return <>
    <header className="org-hero"><div><h1>{t('ai-activity')}</h1><p>{t('aiIntro')}</p></div><Sparkles size={36} aria-hidden="true" /></header>
    <Panel title={t('pipeline')}>
      <ol className="org-pipeline org-final-pipeline">{pipeline.map(([key, Icon], index) =>
        <li key={key}><span><Icon size={19} aria-hidden="true" /></span><div><small aria-hidden="true">{String(index + 1).padStart(2, '0')}</small><strong>{t(key)}</strong></div>{index < pipeline.length - 1 && <ArrowRight className="org-pipeline-arrow" size={16} aria-hidden="true" />}</li>)}</ol>
    </Panel>
    {stats.error && <QueryError error={stats.error} retry={stats.refetch} />}{stats.isPending && <LoadingSpinner />}
    {ai ? <div className="org-metrics">
      {metrics.map(([key, icon, tone]) => <Metric key={key} label={t(key)} value={ai[key]} icon={icon} tone={tone} />)}
    </div> : stats.data && <p>{t('proOnly')}</p>}
    <Panel title={t('recentPipeline')}><p>{t('pipelineScope')}</p>
      {tickets.error && <QueryError error={tickets.error} retry={tickets.refetch} />}{tickets.isPending && <LoadingSpinner />}
      {tickets.data?.length === 0 && <Empty />}
      {Boolean(tickets.data?.length) && <Table className="org-data-table org-compact-table org-pipeline-table"><TableHeader><TableRow>
        {(['tickets', 'status', 'pipelineStage', 'pipelineResult', 'assignee', 'updated'] as const).map((key) => <TableHead key={key}>{t(key)}</TableHead>)}
      </TableRow></TableHeader><TableBody>{rows.map((ticket, index) => {
        const state = stages[index]
        const agent = ticket.assigned_to == null ? undefined : agents.get(ticket.assigned_to)
        return <TableRow key={ticket.id}>
          <TableCell><Link className="org-back" title={ticket.subject} to={'/organization/tickets/' + ticket.id}>{ticketReference(ticket.id)} · {ticket.subject}</Link></TableCell>
          <TableCell>
            {state?.data && <Badge tone={state.data.state === 'failed' ? 'danger' : state.data.state === 'completed' ? 'success' : state.data.state === 'skipped' ? 'neutral' : 'info'}>{record(state.data.state)}</Badge>}
            {state?.isPending && <LoadingSpinner />}{state?.error && <QueryError error={state.error} retry={state.refetch} />}
          </TableCell>
          <TableCell>{state?.data?.stage ? t(`pipelineStages.${state.data.stage}`, { defaultValue: record(state.data.stage) }) : '—'}</TableCell>
          <TableCell>{state?.data?.result ? <Badge tone={state.data.result === 'generated' ? 'success' : 'neutral'}>{record(state.data.result)}</Badge> : '—'}</TableCell>
          <TableCell>{ticket.assigned_to == null ? t('unassigned') : <ProfileIdentity
            name={agent ?? t('agentId', { id: ticket.assigned_to })} initials={Boolean(agent)} />}</TableCell>
          <TableCell><time dateTime={ticket.updated_at}>{new Date(ticket.updated_at).toLocaleDateString(t('localeCode'))}</time></TableCell>
        </TableRow>
      })}</TableBody></Table>}
      <Pager page={page + 1} count={rows.length} previous={page ? () => setPage(page - 1) : undefined}
        next={(tickets.data?.length ?? 0) > 10 ? () => setPage(page + 1) : undefined} />
    </Panel>
  </>
}

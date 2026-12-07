import { Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { useDeferredValue, useId, useState, type FormEvent, type ReactNode } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Link, useLocation, useParams } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { Activity, BarChart3, CreditCard, ArrowLeft, ArrowRight, Bell, Bot, Building2, CalendarDays, Check, CheckCircle2, CircleAlert, ClipboardList, Clock, Cpu, Database, Download, Eye, HardDrive, Layers, ListTodo, Mail, Network, Server, Shield, Tags, Ticket, Users, Wallet, Wrench, X } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Dialog, DialogContent, DialogDescription, DialogTitle } from '@/components/ui/dialog'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Tooltip as Hint, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Empty, Pager, Panel, QueryError } from '@/features/agent/shared'
import { Settings } from '@/features/agent/WorkspacePages'
import '@/features/agent/agent-account.css'
import { Metric } from '@/features/organization/Metric'
import { download, utcWindow, type Usage } from '@/features/organization/api'
import { ProfileIdentity } from '@/components/common/ProfileIdentity'
import { supportLogo } from '@/services/api/support'
import { LoadingSpinner } from '@/components/common/LoadingSpinner'
import { platformKey, platformRequest, usePlatform, usePlatformRead, type Cursor, type Monitoring, type Params, type Row, type Stats } from './api'

const pageSize = 10
const auditActions = [
  "organization_request_approved",
  "organization_request_rejected",
  "organization_activated",
  "organization_deactivated",
  "organization_updated",
  "account_activated",
  "account_deactivated",
  "account_invitation_reactivation_blocked",
  "account_profile_updated",
  "account_created",
  "membership_added",
  "membership_deactivated",
  "membership_role_changed",
  "ownership_transferred",
  "invitation_created",
  "invitation_revoked",
  "invitation_resent",
  "subscription_activated",
  "subscription_renewed",
  "subscription_expired",
  "subscription_canceled",
  "subscription_resumed",
  "subscription_compliance_changed",
  "payment_success",
  "payment_failed"
]
type Page = 'dashboard' | 'requests' | 'organizations' | 'users' | 'subscriptions' | 'transactions'
  | 'analytics' | 'system-health' | 'audit-logs' | 'notifications' | 'settings'
type Column = [string, (row: Row) => ReactNode]
type Filter = { key: string; type?: 'date'; choices?: string[]; directory?: 'organizations' | 'users' }
const total = (items?: Record<string, number>) => Object.values(items ?? {}).reduce((sum, value) => sum + value, 0)
const scalar = (value: unknown) => typeof value === 'number' || typeof value === 'string' ? String(value) : '—'
const plan = (row: Row) => typeof row.plan === 'object' && row.plan !== null ? row.plan as Record<string, unknown> : { name: row.plan }

function useLabels() {
  const { t, i18n } = useTranslation('platform')
  return {
    t, i18n,
    label: (key: string) => t(key, { defaultValue: humanize(key) }),
    date: (value: unknown) => typeof value === 'string' && Number.isFinite(Date.parse(value))
      ? new Intl.DateTimeFormat(i18n.language, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value)) : '—',
    amount: (value: unknown, currency = 'MAD') => new Intl.NumberFormat(i18n.language, { style: 'currency', currency }).format(Number(value)),
  }
}

const humanize = (key: string) => key.replace(/^[a-z]+\./, '').replaceAll('_', ' ').replace(/^./, (letter) => letter.toUpperCase())
const object = (value: unknown): Record<string, unknown> => value && typeof value === 'object' ? value as Record<string, unknown> : {}

function OrganizationName({ row, fallback = '—', linked = true }: { row: Record<string, unknown>; fallback?: string; linked?: boolean }) {
  const [broken, setBroken] = useState<string>()
  const name = typeof row.name === 'string' ? row.name : fallback
  const src = supportLogo(typeof row.logo_url === 'string' ? row.logo_url : null)
  const content = <span className="platform-identity">
    {src && broken !== src ? <img src={src} alt="" loading="lazy" onError={() => setBroken(src)} />
      : <span aria-hidden="true">{name.split(/\s+/).slice(0, 2).map((part) => Array.from(part)[0]).join('').toLocaleUpperCase() || <Building2 size={16} />}</span>}
    <strong>{name}</strong>
  </span>
  return linked && typeof row.id === 'number' ? <Link to={'/admin/organizations/' + row.id}>{content}</Link> : content
}

function DirectoryFilter({ name, directory }: { name: string; directory: 'organizations' | 'users' }) {
  const { t, label } = useLabels()
  const id = useId()
  const [search, setSearch] = useState('')
  const [selected, setSelected] = useState<Row>()
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(-1)
  const phrase = useDeferredValue(search.trim())
  const query = usePlatformRead<Row[]>('/admin/' + directory, { search: phrase || undefined, limit: 10 }, undefined, open)
  const rows = phrase === search.trim() ? query.data ?? [] : []
  const current = rows[active]
  function choose(row: Row) {
    setSelected(row)
    setSearch(scalar(row.name ?? row.full_name))
    setOpen(false)
    setActive(-1)
  }
  return <div className="platform-directory">
    <label htmlFor={id}>{label(name)}</label>
    <Input id={id} role="combobox" autoComplete="off" aria-autocomplete="list" aria-expanded={open}
      aria-controls={open ? id + '-options' : undefined} aria-activedescendant={open && current ? id + '-' + current.id : undefined}
      placeholder={t(directory === 'organizations' ? 'searchOrganization' : 'searchActor')}
      value={search} maxLength={150} onFocus={() => setOpen(true)} onClick={() => setOpen(true)}
      onBlur={() => { setOpen(false); setActive(-1); setSearch(selected ? scalar(selected.name ?? selected.full_name) : '') }}
      onChange={(event) => { setSearch(event.target.value); setSelected(undefined); setOpen(true); setActive(-1) }}
      onKeyDown={(event) => {
        if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
          event.preventDefault()
          setOpen(true)
          const step = event.key === 'ArrowDown' ? 1 : -1
          if (rows.length) setActive((index) => (index < 0 ? step > 0 ? 0 : rows.length - 1 : index + step + rows.length) % rows.length)
        } else if (event.key === 'Enter' && open) {
          event.preventDefault()
          if (current) choose(current)
        } else if (event.key === 'Escape' && open) {
          event.preventDefault()
          setOpen(false)
          setActive(-1)
          setSearch(selected ? scalar(selected.name ?? selected.full_name) : '')
        }
      }} />
    {open && <div className="platform-directory-popup">
      <ul id={id + '-options'} role="listbox" aria-label={label(name)}>
        {rows.map((row) => <li key={row.id} id={id + '-' + row.id} role="option" aria-selected={selected?.id === row.id}
          data-active={current?.id === row.id} onMouseDown={(event) => event.preventDefault()} onClick={() => choose(row)}>
          {directory === 'organizations' ? <OrganizationName row={row} linked={false} /> : <UserIdentity row={row} linked={false} />}
        </li>)}
      </ul>
      {!rows.length && <p role="status">{query.isPending || phrase !== search.trim() ? t('searching') : query.error ? t('searchUnavailable') : t('noResults')}</p>}
    </div>}
    <input type="hidden" name={name} value={selected?.id ?? ''} />
  </div>
}

function Head({ title, children }: { title: Page; children?: ReactNode }) {
  const { t } = useTranslation('platform')
  return <header className="org-heading platform-heading" data-section={title}><div><h1>{t(title)}</h1><p>{t(`subtitle.${title}`)}</p></div>{children}</header>
}

function Grid({ rows, columns }: { rows: Row[]; columns: Column[] }) {
  const { label } = useLabels()
  return rows.length ? <Table className="org-data-table org-compact-table"><TableHeader><TableRow>
    {columns.map(([key]) => <TableHead key={key}>{label(key)}</TableHead>)}
  </TableRow></TableHeader><TableBody>{rows.map((row) => <TableRow key={row.id}>
    {columns.map(([key, render]) => <TableCell key={key}>{render(row)}</TableCell>)}
  </TableRow>)}</TableBody></Table> : <Empty />
}

function Collection({ endpoint, columns, filters = [], cursor = false, params }: {
  endpoint: string; columns: Column[]; filters?: Filter[]; cursor?: boolean; params?: Params
}) {
  const { t, label } = useLabels()
  const [formKey, setFormKey] = useState(0)
  const [filter, setFilter] = useState<Params>({})
  const [pages, setPages] = useState<(string | number | undefined)[]>([undefined])
  const page = pages.length
  const query = usePlatformRead<Row[] | Cursor<Row>>(endpoint, {
    ...params, ...filter, ...(cursor ? { cursor: pages.at(-1), limit: pageSize } : { skip: (page - 1) * pageSize, limit: pageSize + 1 }),
  })
  const response = query.data
  const rows = Array.isArray(response) ? response.slice(0, pageSize).map((row) => ({ ...row, id: row.id ?? Number(row.organization_id) })) : response?.items ?? []
  const next = Array.isArray(response) ? response.length > pageSize : response?.next_cursor != null
  const nextCursor = !Array.isArray(response) ? response?.next_cursor ?? undefined : undefined
  function update(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const values: Params = {}
    for (const [key, value] of new FormData(event.currentTarget)) if (typeof value === 'string' && value.trim()) {
      values[key] = key === 'start' || key === 'end' ? value + 'T00:00:00Z' : value.trim()
    }
    setPages([undefined])
    setFilter(values)
  }
  return <div className="org-stack">
    {filters.length > 0 && <form key={formKey} className="org-filters platform-filters" onSubmit={update}>
      {filters.map(({ key, type, choices, directory }) => directory ? <DirectoryFilter key={key} directory={directory} name={key} /> : <label key={key}>{label(key)}
        {choices ? <select name={key}><option value="">{t('all')}</option>{choices.map((value) => <option key={value} value={value}>{label(key === 'active' ? value === 'true' ? 'active' : 'inactive' : key === 'open_only' ? value === 'true' ? 'open' : 'resolved' : key === 'component' ? 'services.' + value : key === 'action' ? 'audit.' + value : value)}</option>)}</select>
          : <Input name={key} type={type} maxLength={150} placeholder={key === 'search' ? t(endpoint === '/admin/users' ? 'searchPerson' : endpoint === '/admin/subscriptions' ? 'searchOrganization' : 'search') : key === 'reference' ? t('searchReference') : undefined} />}
      </label>)}
      <div className="org-actions"><Button type="submit">{t('apply')}</Button><Button type="reset" variant="ghost" onClick={() => { setFormKey((key) => key + 1); setFilter({}); setPages([undefined]) }}>{t('reset')}</Button></div>
    </form>}
    {query.isPending ? <LoadingSpinner /> : query.error ? <QueryError error={query.error} retry={query.refetch} /> : <Grid rows={rows} columns={columns} />}
    <Pager page={page} count={rows.length} previous={page > 1 ? () => setPages(pages.slice(0, -1)) : undefined}
      next={next ? () => setPages([...pages, nextCursor]) : undefined} />
  </div>
}

function State({ value }: { value: string }) {
  const { label } = useLabels()
  const tone = ['active', 'available', 'approved', 'success', 'resolved'].includes(value) ? 'success'
    : ['inactive', 'unavailable', 'failed', 'rejected'].includes(value) ? 'danger'
      : ['degraded', 'pending', 'open', 'stale'].includes(value) ? 'warning' : 'neutral'
  const Icon = tone === 'success' ? Check : tone === 'danger' ? X : tone === 'warning' ? Clock : undefined
  return <Badge tone={tone}>{Icon && <Icon aria-hidden="true" size={12} />}{label(value)}</Badge>
}

function Action({ subject, operation, url, method = 'POST', reason }: {
  subject: string; operation: string; url: string; method?: string; reason?: 'text' | 'code'
}) {
  const { t, label } = useLabels()
  const scope = usePlatform()
  const client = useQueryClient()
  const [open, setOpen] = useState(false)
  const mutation = useMutation({
    gcTime: 0, mutationFn: (data?: unknown) => platformRequest(scope, url, undefined, { method, data }),
    onSuccess: async () => { setOpen(false); await client.invalidateQueries({ queryKey: platformKey(scope) }) },
  })
  const compact = operation === 'approve' || operation === 'reject'
  const Icon = operation === 'approve' ? Check : X
  return <><Button variant={operation === 'reject' || operation === 'deactivate' ? 'destructive' : 'outline'}
    className={compact ? "platform-icon-button" : undefined} aria-label={label(operation)} title={label(operation)} onClick={() => { mutation.reset(); setOpen(true) }}>
    {compact ? <Icon aria-hidden="true" /> : label(operation)}</Button>
    <Dialog open={open} onOpenChange={(next) => { if (!mutation.isPending) setOpen(next) }}>
      <DialogContent><DialogTitle>{label(operation)}</DialogTitle>
        <DialogDescription>{t('confirm', { subject, action: label(operation) })}</DialogDescription>
        <form className="org-form" onSubmit={(event) => {
          event.preventDefault()
          if (mutation.isPending) return
          const value = String(new FormData(event.currentTarget).get('reason') ?? '').trim()
          if (reason === 'text' && value.length < 3) return
          mutation.mutate(reason === 'text' ? { rejection_reason: value } : reason === 'code' ? { reason_code: value } : undefined)
        }}>
          {reason === 'text' && <label>{t('reason')}<Input name="reason" required minLength={3} maxLength={2000} /></label>}
          {reason === 'code' && <label>{t('reason')}<select name="reason" required>
            {['administrative_review', 'compliance_resolved', 'operations_restored'].map((key) => <option value={key} key={key}>{label(key)}</option>)}
          </select></label>}
          {mutation.error && <QueryError error={mutation.error} />}
          <Button type="submit" variant={operation === 'reject' || operation === 'deactivate' ? 'destructive' : 'primary'} disabled={mutation.isPending}>{label(operation)}</Button>
        </form>
      </DialogContent>
    </Dialog></>
}

function UserIdentity({ row, linked = true }: { row: Record<string, unknown>; linked?: boolean }) {
  const content = <ProfileIdentity name={typeof row.full_name === 'string' ? row.full_name : typeof row.email === 'string' ? row.email : '—'} email={typeof row.email === 'string' ? row.email : undefined} />
  return linked && typeof row.id === 'number' ? <Link to={'/admin/users/' + row.id}>{content}</Link> : content
}

function Applicant({ row }: { row: Row }) {
  const { t } = useLabels()
  const applicant = object(row.applicant)
  return applicant.full_name || applicant.email
    ? <UserIdentity row={applicant} linked={false} /> : <span className="text-muted-foreground">{t('unknownApplicant')}</span>
}

function RoleBadges({ row }: { row: Row }) {
  const { label, t } = useLabels()
  const roles = Array.isArray(row.organization_roles) ? row.organization_roles : []
  return <span className="platform-role-badges">
    {row.is_platform_admin === true && <Badge data-role="platform">{t('platformRole')}</Badge>}
    {roles.map((role) => <Badge key={String(role)} data-role={String(role)}>{label(String(role))}</Badge>)}
    {!row.is_platform_admin && !roles.length && <span className="text-muted-foreground">{t('noOrganizationRole')}</span>}
  </span>
}

function PlanBadge({ value }: { value: unknown }) {
  const { label } = useLabels()
  const code = typeof value === 'string' ? value.toLowerCase() : 'missing'
  return <Badge className="platform-plan" data-plan={code}>{label(code)}</Badge>
}

function Details({ row, kind }: { row: Row; kind: 'request' | 'transaction' | 'audit' }) {
  const { t, label, date, amount } = useLabels()
  const [open, setOpen] = useState(false)
  const [copied, setCopied] = useState(false)
  const [copyFailed, setCopyFailed] = useState(false)
  const audit = kind === 'audit'
  const transaction = kind === 'transaction'
  const title = audit ? label('audit.' + scalar(row.action)) : transaction ? t('transactionDetail') : scalar(row.name)
  const keys = audit ? ['resource_type', 'occurred_at', 'source_type'] : transaction
    ? ['operation', 'created_at', 'confirmed_at'] : ['email', 'organization_type', 'description', 'created_at', 'reviewed_at', 'rejection_reason']
  return <><Button variant="ghost" className="platform-icon-button" title={t('details')} aria-label={t('details')} onClick={() => { setCopied(false); setCopyFailed(false); setOpen(true) }}>
    <Eye aria-hidden="true" /></Button><Dialog open={open} onOpenChange={setOpen}>
    <DialogContent className="platform-detail-dialog"><DialogTitle>{audit && <AuditIcon action={row.action} />}{title}</DialogTitle>
      <DialogDescription>{t(transaction ? 'simulation' : audit ? 'audit-logs' : 'requests')}</DialogDescription>
      <div className="platform-dialog-summary">
        {transaction && <strong className="platform-amount">{amount(row.amount, scalar(row.currency))}</strong>}
        <State value={scalar(audit ? row.result : row.status)} />
      </div>
      {(row.organization || kind === 'request') && <OrganizationName row={object(row.organization)} fallback={scalar(row.name)} />}
      {kind === 'request' && <section><strong>{t('applicant_name')}</strong><Applicant row={row} /></section>}
      {audit && (row.actor ? <UserIdentity row={object(row.actor)} /> : <p>{t(row.actor_type === 'system' ? 'system' : 'unknownActor')}</p>)}
      <dl className="org-breakdown">{keys.map((key) => <div key={key}><dt>{label(key)}</dt><dd>{key.endsWith('_at') ? date(row[key])
        : ['operation', 'source_type', 'resource_type'].includes(key) ? label(scalar(row[key])) : scalar(row[key])}</dd></div>)}</dl>
      {transaction && <section className="platform-technical"><strong>{t('reference')}</strong><p><code>{scalar(row.reference)}</code></p>
        <Button variant="outline" onClick={async () => {
          try { await navigator.clipboard.writeText(scalar(row.reference)); setCopied(true); setCopyFailed(false) }
          catch { setCopyFailed(true) }
        }}>{t(copied ? 'copied' : 'copy')}</Button>{copyFailed && <p role="status">{t('copyFailed')}</p>}</section>}
      {audit && <details className="platform-technical"><summary>{t('technical')}</summary><dl className="org-breakdown">
        {['action', 'actor_id', 'organization_id', 'resource_id', 'source_id'].map((key) => <div key={key}>
          <dt>{label(key)}</dt><dd>{scalar(row[key])}</dd></div>)}
      </dl></details>}
    </DialogContent>
  </Dialog></>
}

function AuditIcon({ action }: { action: unknown }) {
  const category = String(action).split('_')[0]
  const Icon = category === 'account' || category === 'membership' ? Users : category === 'subscription' || category === 'payment' ? CreditCard
    : category === 'invitation' ? Mail : category === 'organization' ? Building2 : Shield
  return <Icon className="platform-audit-icon" aria-hidden="true" size={17} />
}

function Listings({ kind }: { kind: 'requests' | 'organizations' | 'users' | 'subscriptions' | 'transactions' | 'audit-logs' }) {
  const { t, date, amount, label } = useLabels()
  const stats = usePlatformRead<Stats>('/admin/statistics')
  const stored = (key: string): Column => [key, (row) => scalar(row[key])]
  const time = (key: string): Column => [key, (row) => date(row[key])]
  const status: Column = ['status', (row) => <State value={scalar(row.status)} />]
  const active: Column = ['status', (row) => <State value={row.is_active ? 'active' : 'inactive'} />]
  const org: Column = ['organization_id', (row) => row.organization ? <OrganizationName row={object(row.organization)} />
    : <span className="text-muted-foreground">{t(row.organization_id ? 'unknownOrganization' : 'noOrganization')}</span>]
  const detailsLink = (target: string): Column => ['actions', (row) => <Button asChild className="platform-icon-button" variant="ghost">
    <Link to={'/admin/' + target + '/' + row.id} aria-label={t('details')} title={t('details')}><Eye aria-hidden="true" /></Link></Button>]
  let columns: Column[]
  let filters: Filter[]
  let endpoint = '/admin/' + kind
  let counts: Record<string, number> | undefined
  switch (kind) {
    case 'requests':
      counts = stats.data?.organization_requests
      filters = [{ key: 'search' }, { key: 'status', choices: ['pending', 'approved', 'rejected'] }, { key: 'start', type: 'date' }, { key: 'end', type: 'date' }]
      columns = [['name', (row) => <OrganizationName row={object(row.organization)} fallback={scalar(row.name)} />],
        ['applicant_name', (row) => <Applicant row={row} />], status, time('created_at'), ['actions', (row) => <div className="org-actions">
        <Details row={row} kind="request" />
        {row.status === 'pending' && <>
          <Action subject={scalar(row.name)} operation="approve" url={'/organization-requests/' + row.id + '/approve'} />
          <Action subject={scalar(row.name)} operation="reject" url={'/organization-requests/' + row.id + '/reject'} reason="text" />
        </>}
      </div>]]
      break
    case 'organizations':
      counts = stats.data?.organizations
      filters = [{ key: 'search' }, { key: 'active', choices: ['true', 'false'] }, { key: 'plan', choices: ['free', 'pro'] }, { key: 'organization_type' }]
      columns = [['name', (row) => <OrganizationName row={row} />], stored('organization_type'),
        ['plan', (row) => <PlanBadge value={row.plan} />], stored('members_count'), active, time('created_at'), detailsLink('organizations')]
      break
    case 'users':
      counts = stats.data?.users
      filters = [{ key: 'search' }, { key: 'active', choices: ['true', 'false'] }, { key: 'organization_id', directory: 'organizations' }, { key: 'role', choices: ['owner', 'admin', 'member'] }]
      columns = [['name', (row) => <UserIdentity row={row} />], active, time('created_at'),
        ['role', (row) => <RoleBadges row={row} />], detailsLink('users')]
      break
    case 'subscriptions':
      counts = stats.data?.plans
      filters = [{ key: 'search' }, { key: 'plan', choices: ['free', 'pro'] }, { key: 'status', choices: ['active', 'expired', 'cancel_at_end'] }]
      columns = [org, ['plan', (row) => <PlanBadge value={plan(row).code} />], ['amount', (row) => <span className="platform-nowrap">{amount(plan(row).price)}</span>],
        time('starts_at'), ['ends_at', (row) => row.ends_at ? date(row.ends_at) : t('noExpiration')],
        ['status', (row) => <State value={scalar(row.billing_status ?? row.status)} />]]
      break
    case 'transactions':
      counts = stats.data?.simulated_payments
      filters = [{ key: 'reference' }, { key: 'organization_id', directory: 'organizations' }, { key: 'status', choices: ['success', 'failed'] }, { key: 'start', type: 'date' }, { key: 'end', type: 'date' }]
      columns = [['reference', (row) => <code title={scalar(row.reference)}>{scalar(row.reference).slice(0, 8)}…</code>], org,
        ['amount', (row) => <span className="platform-nowrap">{amount(row.amount, scalar(row.currency))}</span>], time('created_at'), status,
        ['actions', (row) => <Details row={row} kind="transaction" />]]
      break
    case 'audit-logs':
      endpoint = '/admin/audit-events'
      filters = [{ key: 'action', choices: auditActions }, { key: 'actor_id', directory: 'users' }, { key: 'organization_id', directory: 'organizations' },
        { key: 'resource_type', choices: ['organization_request', 'organization', 'user', 'membership', 'invitation', 'subscription', 'simulated_payment'] }, { key: 'start', type: 'date' }, { key: 'end', type: 'date' }]
      columns = [['action', (row) => <span className="platform-inline"><AuditIcon action={row.action} />{label('audit.' + scalar(row.action))}</span>],
        ['actor_id', (row) => row.actor ? <UserIdentity row={object(row.actor)} /> : t(row.actor_type === 'system' ? 'system' : 'unknownActor')],
        org, ['resource_type', (row) => label(scalar(row.resource_type))], time('occurred_at'),
        ['actions', (row) => <Details row={row} kind="audit" />]]
  }
  return <><Head title={kind} />
    {kind === 'transactions' && <p>{t('simulation')}</p>}
    {counts && <><p className="platform-caption">{t(kind === 'requests' || kind === 'transactions' ? 'last30Scope' : 'currentScope')}</p>
      <div className="platform-kpis">{Object.entries(counts).map(([key, value]) => <SemanticMetric key={key} name={key} value={value} />)}
        {kind === 'transactions' && <SemanticMetric name="revenue" value={amount(stats.data?.successful_simulated_amount_mad)} />}
      </div></>}
    <Collection endpoint={endpoint} columns={columns} filters={filters} cursor={kind === 'audit-logs'} />
  </>
}

function Memberships({ filter }: { filter: Params }) {
  const { label, date, t } = useLabels()
  return <Panel title={t('memberships')}><Collection endpoint="/admin/memberships" cursor params={filter} columns={[
    ['organization_id', (row) => <OrganizationName row={object(row.organization)} />],
    ['user_id', (row) => <UserIdentity row={object(row.user)} />],
    ['role', (row) => label(scalar(row.role))], ['joined_at', (row) => date(row.joined_at)],
    ['status', (row) => <State value={row.membership_active ? 'active' : 'inactive'} />],
    ['quota_suspended', (row) => label(String(Boolean(row.quota_suspended)))],
    ['user_active', (row) => <State value={row.user_active ? 'active' : 'inactive'} />],
    ['organization_active', (row) => <State value={row.organization_active ? 'active' : 'inactive'} />],
  ]} /></Panel>
}

function OrganizationDetail({ id }: { id: number }) {
  const { t, date, amount } = useLabels()
  const org = usePlatformRead<Row>('/admin/organizations/' + id)
  const subscription = usePlatformRead<Row>('/admin/subscriptions/' + id)
  const usage = usePlatformRead<Usage>('/organizations/' + id + '/subscription/usage')
  if (org.error) return <QueryError error={org.error} retry={org.refetch} />
  if (!org.data) return <LoadingSpinner />
  return <><Back target="organizations" />
    <Panel title={<OrganizationName row={org.data} linked={false} />}><p>{scalar(org.data.organization_type)} · {scalar(org.data.email)} · {date(org.data.created_at)}</p>
      <div className="org-actions"><State value={org.data.is_active ? 'active' : 'inactive'} /><PlanBadge value={org.data.plan} /></div>
      <div className="org-actions">{org.data.is_active
        ? <Action subject={scalar(org.data.name)} operation="deactivate" method="PATCH" url={'/organizations/' + id + '/deactivate'} />
        : <Action subject={scalar(org.data.name)} operation="activate" reason="code" url={'/admin/organizations/' + id + '/activate'} />}</div>
    </Panel>
    <div className="org-grid org-equal-panels"><Panel title={t('subscriptions')}>
      {subscription.error && <QueryError error={subscription.error} retry={subscription.refetch} />}
      {subscription.data && <p>{scalar(plan(subscription.data).name)} · {amount(plan(subscription.data).price)} · {date(subscription.data.starts_at)} → {subscription.data.ends_at ? date(subscription.data.ends_at) : t('noExpiration')}</p>}
      {usage.error && <QueryError error={usage.error} retry={usage.refetch} />}
      {usage.data && <div className="org-quota">{(['tickets', 'documents', 'admins', 'agents'] as const).map((key) => {
        const item = usage.data![key]
        const current = 'used' in item ? item.used : item.operational
        const ratio = current / Math.max(1, item.limit)
        return <div key={key} data-level={ratio >= 1 ? 'limit' : ratio >= .8 ? 'warning' : 'normal'}>
          <span>{t(key)}</span><span className="platform-nowrap">{current} / {item.limit} · {Math.round(ratio * 100)}%</span>
          <progress aria-label={t(key)} max={Math.max(1, item.limit)} value={current} />
        </div>
      })}</div>}
    </Panel>
    <OwnerIdentity id={id} /></div>
    <Memberships filter={{ organization_id: id }} />
  </>
}

function OwnerIdentity({ id }: { id: number }) {
  const { t } = useLabels()
  const membership = usePlatformRead<Cursor<Row>>('/admin/memberships', { organization_id: id, role: 'owner', membership_active: true, limit: 1 })
  const owner = membership.data?.items[0]?.user
  return <Panel title={t('owner')}>
    {membership.error ? <QueryError error={membership.error} retry={membership.refetch} /> : membership.isPending ? <LoadingSpinner />
      : owner ? <OwnerProfile id={Number(object(owner).id)} /> : <Empty />}
  </Panel>
}

function OwnerProfile({ id }: { id: number }) {
  const query = usePlatformRead<Row>('/admin/users/' + id)
  if (query.error) return <QueryError error={query.error} retry={query.refetch} />
  return query.data ? <UserIdentity row={query.data} /> : <LoadingSpinner />
}

function Back({ target }: { target: 'organizations' | 'users' }) {
  const { t } = useLabels()
  return <Link className="platform-inline platform-back" to={'/admin/' + target}><ArrowLeft size={16} />{t(`back.${target}`)}</Link>
}

function UserDetail({ id }: { id: number }) {
  const { t, date } = useLabels()
  const user = usePlatformRead<Row>('/admin/users/' + id)
  if (user.error) return <QueryError error={user.error} retry={user.refetch} />
  if (!user.data) return <LoadingSpinner />
  return <><Back target="users" />
    <Panel title={<UserIdentity row={user.data} linked={false} />}><p>{t('created_at')} · {date(user.data.created_at)}</p>
      <State value={user.data.is_active ? 'active' : 'inactive'} />
      {user.data.is_platform_admin ? <p>{t('platformRole')}</p> : <div className="org-actions">
        <Action subject={scalar(user.data.full_name)} operation={user.data.is_active ? 'deactivate' : 'activate'}
          method={user.data.is_active ? 'DELETE' : 'PATCH'} url={'/users/' + id + (user.data.is_active ? '' : '/activate')} />
      </div>}
    </Panel><Memberships filter={{ user_id: id }} /></>
}

const services = {
  infrastructure: { fastapi: Server, postgresql: Database, pgvector: HardDrive, redis: Cpu },
  ai: { minilm: Network, classifiers: Tags, ollama: Bot },
  background: { rq_knowledge: ListTodo, rq_ticket_ai: Ticket, smtp: Mail, maintenance: Wrench, email_queues: Bell, processing: Activity },
}
const serviceIcons: Record<string, typeof Activity> = { ...services.infrastructure, ...services.ai, ...services.background }

function ServiceName({ name }: { name: string }) {
  const { label } = useLabels()
  const Icon = serviceIcons[name] ?? Activity
  return <span className="platform-inline"><Icon aria-hidden="true" size={17} />{label('services.' + name)}</span>
}

function HealthSummary({ preview = false }: { preview?: boolean }) {
  const { t, label, date } = useLabels()
  const query = usePlatformRead<Monitoring>('/admin/monitoring', undefined, 60_000)
  if (query.error) return <QueryError error={query.error} retry={query.refetch} />
  if (!query.data) return <LoadingSpinner />
  const snapshot = query.data
  const body = <>
    <div className="platform-health-meta"><p>{t('snapshot')} · {date(snapshot.generated_at)} {snapshot.stale && <State value="stale" />}</p>
      {!preview && <Button variant="outline" disabled={query.isFetching} onClick={() => void query.refetch()}><Activity />{t('refresh')}</Button>}
    </div>
    <div className="platform-kpis">
      <SemanticMetric name="components" value={snapshot.components.length} />
      <SemanticMetric name="available" value={snapshot.components.filter((item) => item.state === 'available').length} />
      <SemanticMetric name="attention" value={snapshot.components.filter((item) => item.state !== 'available').length} />
    </div>
    {!preview && Object.entries(services).map(([group, entries]) => <section key={group} className="platform-service-group">
      <h2>{label('serviceGroup.' + group)}</h2>
      <div className="platform-services">{snapshot.components.filter((item) => item.key in entries).map((item) => <article key={item.key}>
        <strong><ServiceName name={item.key} /></strong><State value={item.state} />
        <p title={item.code}>{label('monitorCode.' + item.code)} · {date(item.checked_at)}{item.latency_ms == null ? '' : ' · ' + item.latency_ms + ' ms'}</p>
      </article>)}</div>
    </section>)}
  </>
  return preview ? <Panel title={t('system-health')} action={<ViewAll path="system-health" />}>{body}</Panel> : body
}

function MonitoringPage() {
  const { t, date } = useLabels()
  return <><Head title="system-health" /><HealthSummary />
    <Panel title={t('incidents')}><Collection endpoint="/admin/monitoring/incidents" filters={[{ key: 'component', choices: Object.keys(serviceIcons) }, { key: 'open_only', choices: ['true', 'false'] }]} columns={[
      ['component', (row) => <ServiceName name={scalar(row.component)} />], ['code', (row) => <span title={scalar(row.code)}>{t('monitorCode.' + scalar(row.code), { defaultValue: humanize(scalar(row.code)) })}</span>],
      ['status', (row) => <State value={row.resolved_at ? 'resolved' : 'open'} />],
      ['opened_at', (row) => date(row.opened_at)], ['resolved_at', (row) => date(row.resolved_at)],
    ]} /></Panel>
  </>
}

function Notices() {
  const { t, label, i18n } = useLabels()
  const time = new Intl.DateTimeFormat(i18n.language, { timeStyle: 'short' })
  const scope = usePlatform()
  const client = useQueryClient()
  const [unread, setUnread] = useState(false)
  const [pages, setPages] = useState<(number | undefined)[]>([undefined])
  const params = { scope: 'platform', unread: unread || undefined, cursor: pages.at(-1), limit: pageSize }
  const query = usePlatformRead<Cursor<Row> & { unread_count: number }>('/notifications', params)
  const mark = useMutation({ gcTime: 0,
    mutationFn: (id: number | null) => platformRequest(scope, id === null ? '/notifications/read-all' : '/notifications/' + id + '/read',
      id === null ? { scope: 'platform' } : undefined, { method: id === null ? 'POST' : 'PATCH' }),
    onSuccess: async () => { if (unread) setPages([undefined]); await client.invalidateQueries({ queryKey: platformKey(scope) }) },
  })
  const groups = new Map<string, Row[]>()
  for (const row of query.data?.items ?? []) {
    const day = new Intl.DateTimeFormat(i18n.language, { dateStyle: 'long' }).format(new Date(scalar(row.created_at)))
    groups.set(day, [...(groups.get(day) ?? []), row])
  }
  return <><Head title="notifications"><Button disabled={!query.data?.unread_count || mark.isPending} onClick={() => mark.mutate(null)}>{t('markAll')}</Button></Head>
    {query.data && <p aria-live="polite">{t('unread')}: {query.data.unread_count}</p>}
    <div className="org-actions">{[false, true].map((value) => <Button key={String(value)} variant={unread === value ? 'primary' : 'outline'}
      aria-pressed={unread === value} onClick={() => { setUnread(value); setPages([undefined]) }}>{t(value ? 'unread' : 'all')}</Button>)}</div>
    {mark.error && <QueryError error={mark.error} />}
    {query.error ? <QueryError error={query.error} retry={query.refetch} /> : query.isPending ? <LoadingSpinner /> : query.data.items.length === 0 ? <Empty />
      : <TooltipProvider delayDuration={250}>{[...groups].map(([day, rows]) => <section key={day} className="agent-inbox-group platform-notice-group"><h2>{day}</h2>
        <ul>{rows.map((row) => {
          const kind = scalar(row.kind)
          const data = object(row.data)
          const monitoring = kind.startsWith('monitoring_incident_')
          const organization = typeof data.organization_id === 'number' ? data.organization_id : undefined
          const Icon = monitoring ? kind.endsWith('_resolved') ? CheckCircle2 : CircleAlert : kind.includes('request') ? ClipboardList : Building2
          return <li key={row.id} data-kind={kind} className="agent-inbox-card platform-notice" data-unread={!row.read_at}>
            <span className="agent-inbox-icon" data-tone={kind.endsWith('_resolved') || kind.endsWith('_approved') ? 'green'
              : kind.endsWith('_opened') || kind.endsWith('_rejected') || kind.endsWith('_deactivated') ? 'red' : 'blue'}><Icon size={18} aria-hidden="true" /></span>
            <div className="agent-inbox-copy"><h3>{!row.read_at && <span className="platform-unread-dot" aria-label={t('unread')} role="img" />}
              {t('notice.' + kind, { defaultValue: t('notice.default') })}</h3>
              <p>{monitoring ? label('services.' + scalar(data.component)) : t('noticeDetails.' + kind, { defaultValue: t('noticeDetails.default') })}</p>
              {monitoring && <Link to="/admin/system-health">{t('system-health')}<ArrowRight size={14} aria-hidden="true" /></Link>}
              {organization && !monitoring && <Link to={'/admin/organizations/' + organization}>{t('organization_id')}<ArrowRight size={14} aria-hidden="true" /></Link>}
              {kind.includes('request') && !organization && <Link to="/admin/requests">{t('requests')}<ArrowRight size={14} aria-hidden="true" /></Link>}
            </div>
            <div className="agent-inbox-meta"><time dateTime={scalar(row.created_at)}>{time.format(new Date(scalar(row.created_at)))}</time>
              {!row.read_at && <Hint><TooltipTrigger asChild><Button className="agent-icon-button" variant="ghost" aria-label={t('markRead')}
                disabled={mark.isPending} onClick={() => mark.mutate(row.id)}><Check aria-hidden="true" /></Button></TooltipTrigger>
                <TooltipContent>{t('markRead')}</TooltipContent></Hint>}
            </div>
          </li>
        })}</ul></section>)}</TooltipProvider>}
    <Pager page={pages.length} count={query.data?.items.length ?? 0} previous={pages.length > 1 ? () => setPages(pages.slice(0, -1)) : undefined}
      next={query.data?.next_cursor != null ? () => setPages([...pages, Number(query.data?.next_cursor)]) : undefined} />
  </>
}

const metricStyles = {
  organizations: [Building2, 'blue'], activeUsers: [Users, 'green'], pendingRequests: [Clock, 'gold'],
  periodTickets: [Ticket, 'red'], proSubscriptions: [CreditCard, 'purple'], freeSubscriptions: [Layers, 'blue'],
  revenue: [Wallet, 'red'], active: [CheckCircle2, 'green'], inactive: [X, 'red'],
  pending: [Clock, 'gold'], approved: [CheckCircle2, 'green'], rejected: [X, 'red'],
  success: [CheckCircle2, 'green'], failed: [CircleAlert, 'red'],
  free: [Layers, 'blue'], pro: [CreditCard, 'purple'], missing: [CircleAlert, 'gold'],
  components: [Server, 'blue'], available: [CheckCircle2, 'green'], attention: [CircleAlert, 'red'],
} as const

function SemanticMetric({ name, value }: { name: string; value: string | number }) {
  const { label } = useLabels()
  const [Icon, tone] = metricStyles[name as keyof typeof metricStyles] ?? [Activity, 'blue']
  return <Metric label={label(name)} icon={Icon} tone={tone} value={value} />
}

function Indicators({ stats }: { stats: Stats }) {
  const { t, amount } = useLabels()
  return <div className="platform-indicators"><div className="platform-indicator-grid">
    <SemanticMetric name="organizations" value={total(stats.organizations)} />
    <SemanticMetric name="activeUsers" value={stats.users.active ?? 0} />
    <SemanticMetric name="pendingRequests" value={stats.organization_requests.pending ?? 0} />
    <SemanticMetric name="periodTickets" value={stats.tickets.total} />
    <SemanticMetric name="proSubscriptions" value={stats.plans.pro ?? 0} />
    <SemanticMetric name="freeSubscriptions" value={stats.plans.free ?? 0} />
  </div><div className="platform-finance"><SemanticMetric name="revenue" value={amount(stats.successful_simulated_amount_mad)} /></div>
    <p className="platform-caption">{t('indicatorScope')}</p>
  </div>
}

function PlanMix({ counts }: { counts: Stats['plans'] }) {
  const { t, label } = useLabels()
  const items = ['free', 'pro', 'missing'].map((key, index) => ({
    key, label: label(key), value: counts[key] ?? 0,
    color: ['var(--brand-blue)', 'var(--brand-red)', 'var(--brand-purple)'][index],
  }))
  return <Panel title={t('subscriptions')}>
    <div className="platform-plan-mix">
      {total(counts) > 0 ? <div className="platform-donut"><ResponsiveContainer width="100%" height="100%">
        <PieChart><Pie data={items.filter((item) => item.value > 0)} dataKey="value" nameKey="label" innerRadius="65%" outerRadius="92%" isAnimationActive={false}>
          {items.filter((item) => item.value > 0).map((item) => <Cell key={item.key} fill={item.color} stroke="none" />)}
        </Pie><Tooltip /></PieChart>
      </ResponsiveContainer></div> : <Empty />}
      <dl>{items.map((item) => <div key={item.key}><dt><span style={{ backgroundColor: item.color }} />{item.label}</dt><dd>{item.value}</dd></div>)}</dl>
    </div>
  </Panel>
}

function ViewAll({ path }: { path: Page }) {
  const { t } = useLabels()
  return <Link className="platform-inline platform-back" to={'/admin/' + path}>{t('viewAll')}<ArrowRight size={16} /></Link>
}

function Period({ days, setDays, custom = false }: { days: number; setDays: (days: number) => void; custom?: boolean }) {
  const { t } = useLabels()
  return <label className="platform-inline platform-period"><CalendarDays size={16} aria-hidden="true" /><span className="sr-only">{t('period')}</span>
    <select value={days} onChange={(event) => setDays(Number(event.target.value))}>
      {[7, 30, 90, 365].map((count) => <option value={count} key={count}>{t('days', { count })}</option>)}
      {custom && <option value={0}>{t('customPeriod')}</option>}
    </select><small>UTC</small></label>
}

function Aggregate({ title, counts }: { title: string; counts: Record<string, number> }) {
  const { label } = useLabels()
  const [page, setPage] = useState(1)
  const entries = Object.entries(counts)
  const current = Math.min(page, Math.max(1, Math.ceil(entries.length / pageSize)))
  const rows = entries.slice((current - 1) * pageSize, current * pageSize)
  return <Panel title={title}><dl className="org-breakdown">{rows.map(([key, value]) => <div key={key}><dt>{label(key)}</dt><dd>{value}</dd>
    <progress aria-label={label(key)} value={value} max={Math.max(1, total(counts))} /></div>)}</dl>
    {entries.length > pageSize && <Pager page={current} count={rows.length} total={entries.length} onPage={setPage}
      previous={current > 1 ? () => setPage(current - 1) : undefined} next={current * pageSize < entries.length ? () => setPage(current + 1) : undefined} />}
  </Panel>
}

function Trends({ stats, series = 'organizations_created' }: { stats: Stats; series?: keyof Omit<Stats['timeline'][number], 'day'> }) {
  const { t, label, i18n } = useLabels()
  const formatDay = (day: string) => new Intl.DateTimeFormat(i18n.language, { day: 'numeric', month: 'short', timeZone: 'UTC' }).format(new Date(day))
  const data = stats.timeline.map((point) => ({ ...point, [series]: point[series] ?? 0 }))
  return <Panel title={label(series)}>{data.some((point) => point[series] > 0) ? <div className="platform-chart">
    <ResponsiveContainer width="100%" height="100%"><BarChart data={data}>
      <CartesianGrid stroke="var(--border)" vertical={false} /><XAxis dataKey="day" tickFormatter={formatDay} minTickGap={24} tick={{ fill: 'var(--muted-foreground)', fontSize: 11 }} />
      <YAxis allowDecimals={false} width={32} tick={{ fill: 'var(--muted-foreground)' }} />
      <Tooltip labelFormatter={(day) => formatDay(String(day))} contentStyle={{ background: 'var(--popover)', color: 'var(--popover-foreground)' }} />
      <Bar dataKey={series} name={label(series)} isAnimationActive={false} fill={series === 'simulated_transactions' ? 'var(--brand-red)' : 'var(--brand-blue)'} radius={[4, 4, 0, 0]} />
    </BarChart></ResponsiveContainer></div> : <p className="platform-chart-empty"><BarChart3 aria-hidden="true" />{t('emptyPeriod')}</p>}</Panel>
}

export function AdminDashboard() {
  const { t, date } = useLabels()
  const [days, setDays] = useState(30)
  const stats = usePlatformRead<Stats>('/admin/statistics', utcWindow(days))
  const requests = usePlatformRead<Row[]>('/admin/requests', { limit: 7 })
  const audit = usePlatformRead<Cursor<Row>>('/admin/audit-events', { limit: 7 })
  return <><Head title="dashboard"><Period days={days} setDays={setDays} /></Head>
    {stats.error ? <QueryError error={stats.error} retry={stats.refetch} /> : stats.data ? <>
      <Indicators stats={stats.data} /><div className="org-grid org-equal-panels"><Trends stats={stats.data} /><PlanMix counts={stats.data.plans} /></div>
    </> : <LoadingSpinner />}
    <HealthSummary preview />
    <div className="org-grid org-equal-panels">
      <Panel title={t('requests')} action={<ViewAll path="requests" />}>
        {requests.error ? <QueryError error={requests.error} retry={requests.refetch} /> : requests.data ? <Grid rows={requests.data} columns={[
          ['name', (row) => <OrganizationName row={object(row.organization)} fallback={scalar(row.name)} />], ['status', (row) => <State value={scalar(row.status)} />], ['created_at', (row) => date(row.created_at)],
        ]} /> : <LoadingSpinner />}
      </Panel>
      <Panel title={t('audit-logs')} action={<ViewAll path="audit-logs" />}>
        {audit.error ? <QueryError error={audit.error} retry={audit.refetch} /> : audit.data ? <Grid rows={audit.data.items} columns={[
          ['action', (row) => <span className="platform-inline"><AuditIcon action={row.action} />{t('audit.' + scalar(row.action), { defaultValue: humanize(scalar(row.action)) })}</span>], ['occurred_at', (row) => date(row.occurred_at)],
        ]} /> : <LoadingSpinner />}
      </Panel>
    </div>
  </>
}

function Analytics() {
  const { t } = useLabels()
  const scope = usePlatform()
  const [days, setDays] = useState(30)
  const [custom, setCustom] = useState(() => utcWindow(30))
  const [invalidWindow, setInvalidWindow] = useState(false)
  const period = days ? utcWindow(days) : custom
  const stats = usePlatformRead<Stats>('/admin/statistics', period)
  const exporter = useMutation({
    mutationFn: (format: string) => platformRequest<Blob>(scope, '/admin/exports/' + format, period, { file: true }),
    onSuccess: (file, format) => download(file, 'helpdesk-platform.' + format),
  })
  return <><Head title="analytics"><div className="org-actions">
    <Period days={days} setDays={setDays} custom />
    {['csv', 'pdf'].map((format) => <Button key={format} className="platform-export" data-format={format} variant="outline" disabled={exporter.isPending} onClick={() => exporter.mutate(format)}><Download />{format.toUpperCase()}</Button>)}
  </div></Head>
  {days === 0 && <form className="org-filters platform-filters" onSubmit={(event) => {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    const start = String(data.get('start'))
    const end = String(data.get('end'))
    const duration = (Date.parse(end) - Date.parse(start)) / 86_400_000
    if (!(duration >= 1 && duration <= 366)) { setInvalidWindow(true); return }
    setInvalidWindow(false)
    setCustom({ start, end })
  }}>
    <label>{t('start')}<Input name="start" type="date" required defaultValue={custom.start} /></label>
    <label>{t('end')}<Input name="end" type="date" required defaultValue={custom.end} /></label>
    <Button type="submit">{t('apply')}</Button>
    {invalidWindow && <p role="alert">{t('invalidWindow')}</p>}
  </form>}
  {exporter.error && <QueryError error={exporter.error} />}
  {stats.error ? <QueryError error={stats.error} retry={stats.refetch} /> : stats.data ? <Tabs defaultValue="overview">
    <TabsList className="platform-tabs">{(['overview', 'organizations', 'tickets', 'subscriptions'] as const).map((key) => <TabsTrigger value={key} key={key}>{t(key)}</TabsTrigger>)}</TabsList>
    <TabsContent value="overview" className="org-stack"><Indicators stats={stats.data} /><Trends stats={stats.data} /></TabsContent>
    <TabsContent value="organizations" className="org-grid org-equal-panels"><Aggregate title={t('organizations')} counts={stats.data.organizations} /><Trends stats={stats.data} /></TabsContent>
    <TabsContent value="tickets" className="org-grid org-equal-panels"><Aggregate title={t('status')} counts={stats.data.tickets.by_status} />
      <Aggregate title={t('urgency')} counts={stats.data.tickets.by_urgency} /><Trends stats={stats.data} series="tickets_received" /></TabsContent>
    <TabsContent value="subscriptions" className="org-grid org-equal-panels"><Aggregate title={t('plan')} counts={stats.data.plans} />
      <Aggregate title={t('status')} counts={stats.data.subscriptions} /><Trends stats={stats.data} series="simulated_transactions" /></TabsContent>
  </Tabs> : <LoadingSpinner />}</>
}

export function AdminPage() {
  const { pathname } = useLocation()
  const { id } = useParams()
  const { t } = useLabels()
  const kind = pathname.split('/').filter(Boolean).at(-1)
  if (id) return pathname.includes('/organizations/')
    ? <OrganizationDetail key={id} id={Number(id)} /> : <UserDetail key={id} id={Number(id)} />
  switch (kind) {
    case 'dashboard': return <AdminDashboard />
    case 'analytics': return <Analytics />
    case 'system-health': return <MonitoringPage />
    case 'notifications': return <Notices />
    case 'settings': return <Settings platform horizontal roleName={t('platformRole')} />
    case 'requests': case 'organizations': case 'users': case 'subscriptions': case 'transactions': case 'audit-logs':
      return <Listings key={kind} kind={kind} />
    default: return <Empty />
  }
}


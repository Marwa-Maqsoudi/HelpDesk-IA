import { WorkspaceSkeleton } from '@/components/common/WorkspaceSkeleton'
import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Link, Navigate } from 'react-router-dom'
import { ArrowLeft, Building2, Check, CircleAlert, Copy, Download, Eye, Wallet } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Dialog, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from '@/components/ui/dialog'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Empty, Pager, Panel, QueryError } from '@/features/agent/shared'
import { Metric } from '@/features/organization/Metric'
import { download, orgPath, request, useRead, utcWindow, type Org } from '@/features/organization/api'
import { supportLogo } from '@/services/api/support'
import { useBilling, type Payment } from './billing'
import './billing.css'

type Summary = { successful: number; failed: number; successful_amount_mad: string }
const pageSize = 10

export function PaymentsPage() {
  const { scope } = useBilling()
  return scope.role === 'owner' ? <Payments /> : <Navigate to="/403" replace />
}

function Payments() {
  const { t, base, money } = useBilling()
  const [defaultPeriod] = useState(() => utcWindow(30))
  const [filter, setFilter] = useState({ search: '', status: '', operation: '', ...defaultPeriod })
  const [page, setPage] = useState(1)
  const [invalid, setInvalid] = useState(false)
  const [resetKey, setResetKey] = useState(0)
  const summary = useRead<Summary>(base + '/payments/summary', { start: filter.start, end: filter.end })
  const listing = useRead<Payment[]>(base + '/payments', {
    start: filter.start, end: filter.end, status: filter.status || undefined, operation: filter.operation || undefined,
    search: filter.search || undefined, skip: (page - 1) * pageSize, limit: pageSize + 1,
  })
  const rows = listing.data?.slice(0, pageSize) ?? []
  return <div className="billing-workspace">
    <header className="billing-heading"><div><h1>{t('payments')}</h1><p>{t('academic')}</p></div>
      <Button asChild variant="outline"><Link to="/organization/subscription"><ArrowLeft />{t('subscription')}</Link></Button>
    </header>
    <p className="billing-caption">{t('summaryPeriod', { start: filter.start, end: filter.end })}</p>
    {summary.error ? <QueryError error={summary.error} retry={summary.refetch} /> : summary.data ? <div className="billing-kpis">
      <Metric label={t('successfulAmount')} value={money(summary.data.successful_amount_mad)} icon={Wallet} tone="blue" />
      <Metric label={t('successfulCount')} value={summary.data.successful} icon={Check} tone="green" />
      <Metric label={t('failedCount')} value={summary.data.failed} icon={CircleAlert} tone="red" />
    </div> : <WorkspaceSkeleton kind="cards" />}
    <Panel title={t('paymentHistory')}>
      <form key={resetKey} className="billing-filters" onSubmit={(event) => {
        event.preventDefault()
        const data = new FormData(event.currentTarget)
        const start = String(data.get('start'))
        const end = String(data.get('end'))
        const days = (Date.parse(end) - Date.parse(start)) / 86_400_000
        setInvalid(!(days >= 1 && days <= 366))
        if (!(days >= 1 && days <= 366)) return
        setFilter({ start, end, search: String(data.get('search')).trim(), status: String(data.get('status')), operation: String(data.get('operation')) })
        setPage(1)
      }}>
        <label>{t('search')}<Input name="search" maxLength={36} placeholder={t('searchReference')} /></label>
        <label>{t('status')}<select name="status"><option value="">{t('all')}</option><option value="success">{t('success')}</option>
          <option value="failed">{t('failed')}</option></select></label>
        <label>{t('operation')}<select name="operation"><option value="">{t('all')}</option><option value="upgrade">{t('upgrade')}</option>
          <option value="renew">{t('renew')}</option></select></label>
        <label>{t('start')}<Input name="start" type="date" defaultValue={defaultPeriod.start} required /></label>
        <label>{t('end')}<Input name="end" type="date" defaultValue={defaultPeriod.end} required /></label>
        <div className="billing-actions"><Button type="submit">{t('apply')}</Button><Button type="button" variant="ghost" onClick={() => {
          setFilter({ search: '', status: '', operation: '', ...defaultPeriod })
          setPage(1)
          setInvalid(false)
          setResetKey((value) => value + 1)
        }}>{t('reset')}</Button></div>
      </form>
      {invalid && <p role="alert" className="billing-limit">{t('invalidPeriod')}</p>}
      {listing.error ? <QueryError error={listing.error} retry={listing.refetch} /> : listing.isPending ? <WorkspaceSkeleton kind="table" /> : rows.length
        ? <PaymentTable rows={rows} /> : <Empty />}
      <Pager page={page} count={rows.length} previous={page > 1 ? () => setPage(page - 1) : undefined}
        next={(listing.data?.length ?? 0) > pageSize ? () => setPage(page + 1) : undefined} />
    </Panel>
  </div>
}

function PaymentTable({ rows }: { rows: Payment[] }) {
  const { t, money, date } = useBilling()
  return <Table className="org-data-table billing-table"><TableHeader><TableRow>
    {(['date', 'operation', 'targetPlan', 'amount', 'status', 'actions'] as const).map((key) => <TableHead key={key}>{t(key)}</TableHead>)}
  </TableRow></TableHeader><TableBody>{rows.map((row) => <TableRow key={row.id}>
    <TableCell><time dateTime={row.created_at}>{date(row.created_at)}</time></TableCell>
    <TableCell>{t(row.operation)}</TableCell><TableCell><Badge tone="info">{t('pro')}</Badge></TableCell>
    <TableCell className="billing-nowrap">{money(row.amount, row.currency)}</TableCell>
    <TableCell><ResultBadge payment={row} /></TableCell>
    <TableCell><div className="billing-actions"><PaymentDetails payment={row} />{row.status === 'success' && <Receipt payment={row} compact />}</div></TableCell>
  </TableRow>)}</TableBody></Table>
}

function ResultBadge({ payment }: { payment: Payment }) {
  const { t } = useBilling()
  const Icon = payment.status === 'success' ? Check : CircleAlert
  return <Badge tone={payment.status === 'success' ? 'success' : 'danger'}><Icon size={13} />{t(payment.status)}</Badge>
}

function PaymentDetails({ payment }: { payment: Payment }) {
  const { t, scope, date, money } = useBilling()
  const [copied, setCopied] = useState<'done' | 'error'>()
  const organization = useRead<Org>(orgPath(scope.org))
  const logo = supportLogo(organization.data?.logo_url ?? null)
  return <Dialog onOpenChange={(open) => { if (open) setCopied(undefined) }}>
    <DialogTrigger asChild><Button className="billing-icon-button" variant="ghost" aria-label={t('detail')} title={t('detail')}><Eye /></Button></DialogTrigger>
    <DialogContent className="billing-dialog">
      <DialogTitle>{t('detail')}</DialogTitle><DialogDescription>{t('academic')}</DialogDescription>
      <div className="billing-detail-amount"><strong>{money(payment.amount, payment.currency)}</strong><ResultBadge payment={payment} /></div>
      <div className="billing-org">{logo ? <img src={logo} alt="" /> : <Building2 />}{organization.data?.name ?? scope.name}</div>
      <dl className="billing-dates"><div><dt>{t('operation')}</dt><dd>{t(payment.operation)}</dd></div>
        <div><dt>{t('date')}</dt><dd>{date(payment.created_at)}</dd></div>
        <div><dt>{t('confirmation')}</dt><dd>{date(payment.confirmed_at)}</dd></div></dl>
      {payment.failure_code && <p className="billing-limit">{t('failedUnchanged')}</p>}
      <div className="billing-reference"><strong>{t('reference')}</strong><code>{payment.reference}</code>
        <Button variant="outline" onClick={async () => {
          try { await navigator.clipboard.writeText(payment.reference); setCopied('done') } catch { setCopied('error') }
        }}><Copy />{t('copy')}</Button>
        {copied && <p role="status">{t(copied === 'done' ? 'copied' : 'copyError')}</p>}
      </div>
      {payment.status === 'success' && <Receipt payment={payment} />}
    </DialogContent>
  </Dialog>
}

function Receipt({ payment, compact = false }: { payment: Payment; compact?: boolean }) {
  const { t, scope } = useBilling()
  const receipt = useMutation({
    gcTime: 0,
    mutationFn: () => request<Blob>(scope, 'GET', orgPath(scope.org) + '/subscription/payments/' + payment.id + '/receipt', { file: true }),
    onSuccess: (pdf) => download(pdf, 'helpdesk-receipt-' + payment.reference + '.pdf'),
  })
  return <span className="billing-receipt"><Button className={compact ? 'billing-icon-button' : undefined} variant="outline" disabled={receipt.isPending}
    aria-label={t('receipt')} title={t('receipt')} onClick={() => receipt.mutate()}><Download />{!compact && t('receipt')}</Button>
    {receipt.error && <span role="alert">{t('receiptError')}</span>}
  </span>
}

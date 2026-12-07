import { WorkspaceSkeleton } from '@/components/common/WorkspaceSkeleton'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { ArrowRight, BookOpen, CalendarDays, Check, CircleAlert, CreditCard, Layers, Shield, Ticket, Users } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from '@/components/ui/dialog'
import { Empty, Pager, Panel, QueryError } from '@/features/agent/shared'
import { orgPath, useRead, useWrite, type Subscription, type Usage } from '@/features/organization/api'
import { api } from '@/services/api/client'
import { Checkout } from './Checkout'
import { CompliancePanel } from './Compliance'
import { useBilling, type Plan } from './billing'
import './billing.css'

export function SubscriptionPage() {
  const { t, base, scope, money, date } = useBilling()
  const subscription = useRead<Subscription>(base)
  const usage = useRead<Usage>(base + '/usage')
  const plans = useQuery({ queryKey: ['billing-plan-catalog'], queryFn: async ({ signal }) => (await api.get<Plan[]>('/plans', { signal })).data })
  const [now, setNow] = useState(Date.now)
  const endsAt = subscription.data?.ends_at
  const refetch = subscription.refetch
  useEffect(() => {
    if (!endsAt) return
    const deadline = Date.parse(endsAt)
    const timer = window.setInterval(() => {
      const time = Date.now()
      setNow(time)
      if (time >= deadline) void refetch()
    }, 30_000)
    return () => window.clearInterval(timer)
  }, [endsAt, refetch])
  if (subscription.error) return <QueryError error={subscription.error} retry={subscription.refetch} />
  if (!subscription.data) return <WorkspaceSkeleton kind="details" />
  const current = subscription.data
  const pro = plans.data?.find((plan) => plan.code === 'pro')
  const remaining = current.ends_at ? Math.max(0, Math.ceil((Date.parse(current.ends_at) - now) / 86_400_000)) : null
  const owner = scope.role === 'owner'
  return <div className="billing-workspace">
    <header className="billing-heading"><div><h1>{t('subscription')}</h1><p>{t(owner ? 'subscriptionIntro' : 'readOnlyIntro')}</p></div>
      {owner && <Button asChild variant="outline"><Link to="/organization/payments">{t('payments')}<ArrowRight /></Link></Button>}
    </header>
    <section className="billing-plan-hero">
      <div className="billing-plan-title"><div className="billing-mark"><CreditCard aria-hidden="true" /></div>
        <div><p>{t('currentPlan')}</p><h2>{current.plan.name}</h2></div>
        <Badge tone={current.cancel_at_end ? 'warning' : 'success'}>{t(current.cancel_at_end ? 'scheduled' : current.status)}</Badge>
      </div>
      <div className="billing-price"><strong>{money(current.plan.price, current.plan.currency)}</strong><span> / {t('month')}</span></div>
      <dl className="billing-dates"><div><dt>{t('activatedAt')}</dt><dd>{date(current.starts_at)}</dd></div>
        <div><dt>{t('expiresAt')}</dt><dd>{current.ends_at ? date(current.ends_at) : t('noExpiration')}</dd></div>
        {remaining !== null && <div><dt>{t('remaining')}</dt><dd>{t('daysLeft', { count: remaining })}</dd></div>}</dl>
      {owner && <div className="billing-actions">
        {pro && <Checkout plan={pro} operation={current.can_renew || current.plan.code === 'pro' ? 'renew' : 'upgrade'} />}
        {current.plan.code === 'pro' && <Lifecycle current={current} />}
      </div>}
    </section>
    {remaining !== null && remaining <= 3 && <div className="billing-alert" role="status"><CircleAlert />{t('expiring', { date: date(current.ends_at) })}</div>}
    {current.cancel_at_end && <p className="billing-caption">{t('cancelScheduled', { date: date(current.ends_at) })}</p>}
    <section><h2 className="billing-section-title">{t('resourceUsage')}</h2>
      {usage.error ? <QueryError error={usage.error} retry={usage.refetch} /> : usage.data ? <UsageCards usage={usage.data} /> : <WorkspaceSkeleton kind="cards" />}
    </section>
    {owner && usage.data && (usage.data.required_actions.length > 0 || usage.data.admins.suspended + usage.data.agents.suspended + usage.data.documents.suspended > 0) && <CompliancePanel />}
    <section><h2 className="billing-section-title">{t('compare')}</h2>
      {plans.error ? <QueryError error={plans.error} retry={plans.refetch} /> : plans.data ? <div className="billing-plans">
        {plans.data.map((plan) => <article key={plan.code} className="billing-comparison" data-active={plan.code === current.plan.code}>
          <div className="billing-plan-title"><Layers aria-hidden="true" /><h3>{plan.name}</h3>
            {plan.code === current.plan.code && <Badge tone="info">{t('currentPlan')}</Badge>}</div>
          <p className="billing-price"><strong>{money(plan.price, plan.currency)}</strong> / {t('month')}</p>
          <ul>{(['tickets', 'documents', 'owners', 'admins', 'agents'] as const).map((key) => <li key={key}><Check size={16} />{t(key)} <strong>{new Intl.NumberFormat().format(plan[key])}</strong></li>)}
            <li><Check size={16} />{t(plan.dashboard === 'advanced' ? 'advanced' : 'essential')}</li></ul>
        </article>)}
      </div> : <WorkspaceSkeleton kind="cards" />}
    </section>
    {owner && <><History /><Button asChild variant="outline"><Link to="/organization/notifications">{t('notifications')}<ArrowRight /></Link></Button></>}
  </div>
}

function UsageCards({ usage }: { usage: Usage }) {
  const { t, date } = useBilling()
  const cards = [['tickets', Ticket], ['documents', BookOpen], ['admins', Shield], ['agents', Users]] as const
  return <div className="billing-usage">{cards.map(([key, Icon]) => {
    const resource = usage[key]
    const suspended = 'suspended' in resource ? resource.suspended : 0
    const used = 'used' in resource ? resource.used : resource.operational + suspended
    const percent = resource.limit ? 100 * used / resource.limit : 0
    return <article key={key} data-level={percent >= 100 ? 'full' : percent >= 80 ? 'near' : 'normal'}>
      <h3><Icon size={18} />{t(key)}</h3><p><strong>{used} / {resource.limit}</strong><span>{Math.round(percent * 10) / 10}%</span></p>
      <progress aria-label={t(key)} max={Math.max(1, resource.limit)} value={Math.min(used, resource.limit)} />
      {suspended > 0 && <p>{t('suspendedCount', { count: suspended })}</p>}
      {resource.over_limit && <p className="billing-limit">{t('overLimit')}</p>}
      {key === 'tickets' && <small>{t('quotaReset', { date: date(usage.tickets.reset_at) })}</small>}
    </article>
  })}</div>
}

function Lifecycle({ current }: { current: Subscription }) {
  const { t, base, date } = useBilling()
  const [open, setOpen] = useState(false)
  const mutation = useWrite()
  const action = current.cancel_at_end ? 'resume' : 'cancel'
  const offer = useRead<Plan>('/plans/free')
  return <Dialog open={open} onOpenChange={(next) => { if (!mutation.isPending) { setOpen(next); if (next) mutation.reset() } }}>
    <DialogTrigger asChild><Button variant="outline">{t(action)}</Button></DialogTrigger>
    <DialogContent className="billing-dialog"><DialogTitle>{t(action)}</DialogTitle>
      <DialogDescription>{t(action === 'cancel' ? 'cancelTerms' : 'resumeTerms', { date: date(current.ends_at) })}</DialogDescription>
      {offer.data && action === 'cancel' && <p>{t('freeLimits', { admins: offer.data.admins, agents: offer.data.agents, documents: offer.data.documents, tickets: offer.data.tickets })}</p>}
      {mutation.error && <QueryError error={mutation.error} />}
      <Button variant={action === 'cancel' ? 'destructive' : 'primary'} disabled={mutation.isPending}
        onClick={() => mutation.mutate({ url: base + '/' + action }, { onSuccess: () => setOpen(false) })}>{t(action)}</Button>
    </DialogContent>
  </Dialog>
}

type Event = { id: number; new_plan: 'free' | 'pro'; event: 'initial_free' | 'activated' | 'renewed' | 'expired' | 'canceled' | 'resumed'; occurred_at: string }
function History() {
  const { scope, t, date } = useBilling()
  const [page, setPage] = useState(1)
  const query = useRead<Event[]>(orgPath(scope.org) + '/subscription/history', { skip: (page - 1) * 10, limit: 11 })
  const rows = query.data?.slice(0, 10) ?? []
  return <Panel title={t('history')}>
    {query.error ? <QueryError error={query.error} retry={query.refetch} /> : query.isPending ? <WorkspaceSkeleton kind="table" /> : rows.length
      ? <ul className="billing-history">{rows.map((row) => <li key={row.id}><CalendarDays aria-hidden="true" size={17} />
        <span>{t(`event.${row.event}`)}</span><time dateTime={row.occurred_at}>{date(row.occurred_at)}</time></li>)}</ul> : <Empty />}
    <Pager page={page} count={rows.length} previous={page > 1 ? () => setPage(page - 1) : undefined}
      next={(query.data?.length ?? 0) > 10 ? () => setPage(page + 1) : undefined} />
  </Panel>
}

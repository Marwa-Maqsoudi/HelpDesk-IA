import { useQueries, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { ArrowRight, Bell, Check, CheckCheck, CircleAlert, CircleCheck, Sparkles, Ticket, TriangleAlert } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { Popover } from 'radix-ui'
import { Button } from '@/components/ui/button'
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip'
import { Empty, Pager, QueryError } from '@/features/agent/shared'
import { useAuthStore } from '@/stores/authStore'
import { agentRequest, type Ticket as TicketData } from '@/features/agent/api'
import { WorkspaceSkeleton } from '@/components/common/WorkspaceSkeleton'
import { audiences, inboxPage, useInbox, useMark, type Notice, type Audience } from './inbox'
import '@/features/agent/agent-account.css'
import './inbox.css'

function style(kind: string) {
  if (kind === 'ai_proposal_available') return { Icon: Sparkles, tone: 'purple' }
  if (kind.endsWith('_resolved') || /(?:success|approved|accepted|confirmed|indexed|activated|renewed|resumed)$/.test(kind))
    return { Icon: CircleCheck, tone: 'green' }
  if (/(?:failed|rejected|deactivated)$/.test(kind)) return { Icon: CircleAlert, tone: 'red' }
  if (/(?:threshold|reminder|canceled|expired|opened|unassigned)$/.test(kind)) return { Icon: TriangleAlert, tone: 'orange' }
  if (kind.startsWith('ticket_')) return { Icon: Ticket, tone: 'blue' }
  return { Icon: Bell, tone: 'blue' }
}

function NoticeList({ items, base, onRead, busy, compact = false }: {
  items: Notice[]; base: string; onRead: (id: number) => void; busy: boolean; compact?: boolean
}) {
  const { t, i18n } = useTranslation('agent')
  const { t: tr } = useTranslation('feedback')
  const { t: platform } = useTranslation('platform')
  const { t: organization } = useTranslation('organization')
  const role = useAuthStore((state) => state.workspace?.role)
  const { scope } = useInbox()
  const ids = !compact && scope.org ? [...new Set(items.flatMap((item) => item.ticket_id ? [item.ticket_id] : []))] : []
  const subjects = useQueries({ queries: ids.map((id) => ({
    queryKey: ['private', 'inbox-subject', scope.org, scope.user, id],
    queryFn: ({ signal }: { signal: AbortSignal }) => agentRequest<TicketData>({ ...scope, org: scope.org! }, 'GET', '/tickets/' + id, { signal }),
    retry: false,
  })) })
  const groups = new Map<string, Notice[]>()
  const day = new Intl.DateTimeFormat(i18n.language, { dateStyle: 'long' })
  const time = new Intl.DateTimeFormat(i18n.language, { timeStyle: 'short' })
  for (const item of items) {
    const label = compact ? '' : day.format(new Date(item.created_at))
    groups.set(label, [...(groups.get(label) ?? []), item])
  }
  return <TooltipProvider delayDuration={250}>{[...groups].map(([label, list]) => <section className="agent-inbox-group" key={label}>
    {label && <h2>{label}</h2>}
    <ul>{list.map((notice) => {
      const { Icon, tone } = style(notice.kind)
      const subject = notice.ticket_id === null ? undefined : subjects[ids.indexOf(notice.ticket_id)]?.data?.subject
      const orgId = notice.data?.organization_id
      const destination = subject ? { to: base + '/tickets/' + notice.ticket_id, label: subject }
        : notice.scope === 'platform' && notice.kind.startsWith('monitoring_incident_') ? { to: '/admin/system-health', label: platform('system-health') }
          : notice.scope === 'platform' && notice.kind.startsWith('organization_request_') ? { to: '/admin/requests', label: platform('requests') }
          : notice.scope === 'platform' && typeof orgId === 'number' && Number.isSafeInteger(orgId) && orgId > 0
            ? { to: '/admin/organizations/' + orgId, label: platform('organization_id') }
            : notice.scope !== 'platform' && notice.kind.startsWith('document_')
              ? { to: base + '/knowledge', label: t('knowledge') }
              : role === 'owner' && notice.kind.startsWith('payment_')
                ? { to: '/organization/payments', label: organization('payments') }
                : (role === 'owner' || role === 'admin') && /^(?:subscription_|quota_)/.test(notice.kind)
                  ? { to: '/organization/subscription', label: organization('subscription') } : undefined
      const label = tr(`noticeTitle.${notice.kind}`, { defaultValue: t(`states.${notice.kind}`, { defaultValue: tr('notification') }) })
      const title = notice.scope === 'platform' ? platform('notice.' + notice.kind, { defaultValue: label }) : label
      const component = notice.data?.component
      const description = typeof component === 'string' && notice.scope === 'platform'
        ? platform('services.' + component, { defaultValue: tr('monitoringUpdate') })
        : tr(`notice.${notice.kind}`, { defaultValue: tr('workspaceUpdate') })
      return <li key={notice.id} className="agent-inbox-card" data-unread={!notice.read_at}>
        <span className="agent-inbox-icon" data-tone={tone}><Icon size={18} aria-hidden="true" /></span>
        <div className="agent-inbox-copy"><h3>{title}{!notice.read_at && <span className="agent-unread-dot" aria-label={t('unreadLabel')} />}</h3>
          <p>{description}</p>
          {!compact && destination && <Link className="agent-inbox-ticket" to={destination.to}>{destination.label}<ArrowRight size={14} /></Link>}
        </div>
        <div className="agent-inbox-meta"><time dateTime={notice.created_at}>{time.format(new Date(notice.created_at))}</time>
          {!notice.read_at && <Tooltip><TooltipTrigger asChild><Button className="agent-icon-button" variant="ghost" aria-label={t('markRead')}
            disabled={busy} onClick={() => onRead(notice.id)}><Check aria-hidden="true" /></Button></TooltipTrigger>
            <TooltipContent>{t('markRead')}</TooltipContent></Tooltip>}
        </div>
      </li>
    })}</ul>
  </section>)}</TooltipProvider>
}

export function InboxBell({ base }: { base: string }) {
  const { t } = useTranslation('agent')
  const { t: tr } = useTranslation('feedback')
  const { scope, recent, count, pending, error } = useInbox()
  const [open, setOpen] = useState(false)
  const mark = useMark(scope)
  return <Popover.Root open={open} onOpenChange={setOpen}>
    <Popover.Trigger asChild><Button className="workspace-bell" variant="ghost" aria-label={count === undefined ? t('notifications') : t('unreadCount', { count })}>
      <Bell size={19} />{Boolean(count) && <b className="workspace-count" aria-hidden="true">{count! > 99 ? '99+' : count}</b>}
    </Button></Popover.Trigger>
    <Popover.Portal><Popover.Content className="inbox-popover" sideOffset={8} align="end" collisionPadding={10} aria-label={t('notifications')}>
      <header><strong>{t('notifications')}</strong>{count !== undefined && <span className="agent-inbox-count">{t('unreadCount', { count })}</span>}</header>
      <div className="inbox-preview">
        {error && <p role="status">{tr('notificationsUnavailable')}</p>}
        {pending && !recent.length ? <WorkspaceSkeleton kind="inbox" /> : recent.length
          ? <NoticeList items={recent} base={base} onRead={mark.mutate} busy={mark.isPending} compact /> : !error && <Empty title={tr('emptyInbox')} />}
      </div>
      {mark.error && <QueryError error={mark.error} />}
      <footer><Button variant="ghost" disabled={!count || mark.isPending} onClick={() => mark.mutate(audiences(scope))}><CheckCheck />{t('readAll')}</Button>
        <Link to={base + '/notifications'} onClick={() => setOpen(false)}>{tr('viewNotifications')} <ArrowRight size={15} /></Link></footer>
    </Popover.Content></Popover.Portal>
  </Popover.Root>
}

export function NotificationCenter({ base }: { base: string }) {
  const { t } = useTranslation('agent')
  const { t: tr } = useTranslation('feedback')
  const { scope, count } = useInbox()
  const scopes = audiences(scope)
  const [audience, setAudience] = useState<Audience>(scopes[0])
  const [cursors, setCursors] = useState<(number | undefined)[]>([undefined])
  const [unread, setUnread] = useState(false)
  const list = useQuery(inboxPage(scope, audience, cursors.at(-1), unread))
  const mark = useMark(scope)
  function read(action: number | Audience[]) {
    mark.mutate(action, { onSuccess: () => { if (unread) setCursors([undefined]) } })
  }
  return <section className="agent-account agent-inbox unified-inbox">
    <header className="agent-heading agent-account-heading">
      <div><h1>{t('notifications')}</h1><p>{t('notificationIntro')}</p></div>
      <div className="agent-actions">{count !== undefined && <span className="agent-inbox-count" aria-live="polite">{t('unreadCount', { count })}</span>}
        <Button variant="outline" disabled={mark.isPending || !list.data?.unread_count} onClick={() => read([audience])}><CheckCheck />{t('readAll')}</Button></div>
    </header>
    <div className="agent-inbox-toolbar">
      {scopes.length > 1 && <div className="agent-segment" role="group" aria-label={t('notificationScope')}>
        {scopes.map((value) => <Button key={value} variant="ghost" aria-pressed={audience === value}
          onClick={() => { setAudience(value); setCursors([undefined]) }}>{t(value === 'personal' ? 'personal' : 'organization')}</Button>)}
      </div>}
      <div className="agent-segment" role="group" aria-label={t('notificationFilter')}>
        {[false, true].map((value) => <Button key={String(value)} variant="ghost" aria-pressed={unread === value}
          onClick={() => { setUnread(value); setCursors([undefined]) }}>{t(value ? 'unreadLabel' : 'allNotifications')}</Button>)}
      </div>
    </div>
    {mark.error && <QueryError error={mark.error} />}
    {list.error ? <QueryError error={list.error} retry={list.refetch} /> : list.isPending ? <WorkspaceSkeleton kind="inbox" /> : list.data.items.length === 0
      ? <Empty title={tr('emptyInbox')} /> : <NoticeList items={list.data.items} base={base} onRead={read} busy={mark.isPending} />}
    <Pager page={cursors.length} count={list.data?.items.length ?? 0} previous={cursors.length > 1 ? () => setCursors(cursors.slice(0, -1)) : undefined}
      next={list.data?.next_cursor != null ? () => setCursors([...cursors, list.data?.next_cursor ?? undefined]) : undefined} />
  </section>
}

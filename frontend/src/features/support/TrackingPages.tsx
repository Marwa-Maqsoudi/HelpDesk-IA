import { useEffect, useState } from 'react'
import { Check, Clock3, MessageSquare, RefreshCw, ShieldCheck } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { useSubmission } from '@/features/auth/useSubmission'
import { resolveLanguage } from '@/locales/i18n'
import { formatDateTime } from '@/utils/format'
import { confirmSupportTicket, exchangeSupportLink, getTrackedTicket, type PublicTicket } from '@/services/api/support'
import { ApiError } from '@/services/api/errors'
import { SupportHero } from './SupportLayout'
import { SupportError } from './SupportForms'
import { clearSupportToken, readSupportFragment, takeSupportToken } from './supportLinks'

function useLink(kind: 'confirm' | 'track') {
  const [link, setLink] = useState(() => ({ token: takeSupportToken(kind), version: 0 }))
  useEffect(() => {
    function replace() {
      if (!window.location.hash) return
      readSupportFragment()
      setLink(({ version }) => ({ token: takeSupportToken(kind), version: version + 1 }))
    }
    window.addEventListener('hashchange', replace)
    return () => window.removeEventListener('hashchange', replace)
  }, [kind])
  return link
}

function RecoveryLink() {
  const { t } = useTranslation('support')
  return <Button asChild variant="outline"><Link to="/support/recover">{t('nav.recover')}</Link></Button>
}

export function ConfirmPage() {
  const { t } = useTranslation('support')
  const { token, version } = useLink('confirm')
  return <><SupportHero title={t('confirm.title')} description={t('confirm.copy')} />
    <div className="support-width py-6"><Confirmation key={version} token={token} /></div>
  </>
}

function Confirmation({ token }: { token: string | null }) {
  const { t } = useTranslation('support')
  const [reference, setReference] = useState<string | null>(null)
  const submit = useSubmission()
  const unavailable = submit.error?.status === 410
  return <section className="support-panel max-w-xl space-y-4">
    <ShieldCheck aria-hidden="true" className="size-8 text-primary" />
    {reference ? <div role="status" className="space-y-2">
      <h2 className="text-xl font-bold">{t('confirm.success')}</h2>
      <p>{t('confirm.wait')}</p><p className="break-all text-sm"><span className="font-semibold">{t('fields.reference')}</span>{' '}{reference}</p>
    </div> : token ? <>
      <SupportError error={submit.error} />
      {!unavailable && <Button disabled={submit.busy} aria-busy={submit.busy} variant="gradient" onClick={() => void submit.run(async (signal) => {
        const result = await confirmSupportTicket(token, signal)
        if (!signal.aborted) { clearSupportToken(); setReference(result.reference) }
      })}>{t(submit.busy ? 'loading' : 'confirm.action')}</Button>}
    </> : <p>{t('confirm.missing')}</p>}
    <div className="flex flex-wrap gap-2"><Button asChild variant="outline"><Link to="/support">{t('directory.all')}</Link></Button><RecoveryLink /></div>
  </section>
}

export function TrackingPage() {
  const { t } = useTranslation('support')
  const { token, version } = useLink('track')
  return <><SupportHero title={t('tracking.title')} description={t('tracking.copy')} />
    <div className="support-width py-6"><TrackingAccess key={version} token={token} /></div>
  </>
}

type TrackingAccess = { secret: string; expiresAt: number; ticket: PublicTicket }

function TrackingAccess({ token }: { token: string | null }) {
  const { t } = useTranslation('support')
  const [access, setAccess] = useState<TrackingAccess | null>(null)
  const [expired, setExpired] = useState(false)
  const [invalid, setInvalid] = useState(false)
  const submit = useSubmission()
  useEffect(() => {
    if (!access) return
    const timer = window.setTimeout(() => { setAccess(null); setExpired(true) }, Math.max(0, access.expiresAt - Date.now()))
    return () => window.clearTimeout(timer)
  }, [access])

  if (access) return <ActiveTracking initial={access} invalidate={() => { setAccess(null); setExpired(true) }} />
  return <section className="support-panel max-w-xl space-y-4">
    <p>{t(expired || invalid ? 'errors.expired' : token ? 'tracking.ready' : 'tracking.missing')}</p>
    {!invalid && <SupportError error={submit.error} />}
    {token && !expired && !invalid && <Button disabled={submit.busy} variant="gradient" onClick={() => void submit.run(async (signal) => {
      try {
        const result = await exchangeSupportLink(token, signal)
        const expiresAt = Date.now() + result.expires_in * 1000
        const ticket = await getTrackedTicket(result.access_token, signal)
        if (!signal.aborted) {
          clearSupportToken()
          setAccess({ secret: result.access_token, expiresAt, ticket })
        }
      } catch (error) {
        if (!signal.aborted && error instanceof ApiError && error.status === 401) { clearSupportToken(); setInvalid(true) }
        throw error
      }
    })}>{t(submit.busy ? 'loading' : 'tracking.open')}</Button>}
    <RecoveryLink />
  </section>
}

function ActiveTracking({ initial, invalidate }: { initial: TrackingAccess; invalidate: () => void }) {
  const { t, i18n } = useTranslation('support')
  const lang = resolveLanguage(i18n.resolvedLanguage)
  const [ticket, setTicket] = useState(initial.ticket)
  const submit = useSubmission()
  const publication = ticket.events.findLast((event) => event.type === 'published')
  const chronologicallyLast = ticket.events.at(-1)
  const date = (value: string) => formatDateTime(new Date(value), lang)
  return <>
    <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
      <div className="min-w-0"><h2 className="break-words text-2xl font-bold">{ticket.organization.name}</h2>
        <p className="mt-2 break-all text-sm text-muted-foreground">{t('fields.reference')} {ticket.reference}</p>
        <p className="mt-1 flex items-center gap-2 text-sm text-muted-foreground"><Clock3 aria-hidden="true" className="size-4" />{t('tracking.created', { date: date(ticket.created_at) })}</p>
        {chronologicallyLast && <p className="mt-1 text-sm text-muted-foreground">{t('tracking.updated', { date: date(chronologicallyLast.at) })}</p>}
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <Badge className="bg-secondary text-primary">{t(`statuses.${ticket.status}`)}</Badge>
        <Button variant="outline" disabled={submit.busy} onClick={() => void submit.run(async (signal) => {
          try {
            const value = await getTrackedTicket(initial.secret, signal)
            if (!signal.aborted) {
              if (value.reference !== initial.ticket.reference) { invalidate(); return }
              setTicket(value)
            }
          } catch (error) {
            if (!signal.aborted && error instanceof ApiError && [401, 403, 404, 410].includes(error.status ?? 0)) invalidate()
            throw error
          }
        })}><RefreshCw aria-hidden="true" />{t(submit.busy ? 'loading' : 'tracking.refresh')}</Button>
      </div>
    </div>
    <SupportError error={submit.error} />
    <div className="mt-4 grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.65fr)]">
      <section className="support-panel">
        <h3 className="mb-4 text-xl font-bold">{t('tracking.progress')}</h3>
        <ol className="space-y-2 border-s border-border ps-3">
          {ticket.events.map((event, index) => <li key={index} className="flex items-start gap-3 py-2">
            <Check aria-hidden="true" className="size-4 shrink-0 text-success" /><div><p className="font-semibold">{t(`events.${event.type}`)}</p><time dateTime={event.at} className="text-sm text-muted-foreground">{date(event.at)}</time></div>
          </li>)}
        </ol>
      </section>
      <section className="support-panel">
        <h3 className="flex items-center gap-2 text-xl font-bold"><MessageSquare aria-hidden="true" className="text-primary" />{t('tracking.response')}</h3>
        {ticket.published_response == null ? <p className="mt-4 text-muted-foreground">{t('tracking.wait')}</p> : <>
          {publication && <time dateTime={publication.at} className="mt-2 block text-sm text-muted-foreground">{date(publication.at)}</time>}
          <PublishedReply ticket={ticket} />
        </>}
      </section>
    </div>
  </>
}

function secureHref(value: string | null | undefined) {
  if (!value) return undefined
  try {
    const url = new URL(value)
    return url.protocol === 'https:' && !url.username && !url.password ? url.href : undefined
  } catch { return undefined }
}

function PublishedReply({ ticket }: { ticket: PublicTicket }) {
  const blocks = ticket.published_content
  if (!blocks?.length) return <p className="mt-4 whitespace-pre-wrap [overflow-wrap:anywhere]">{ticket.published_response}</p>
  const groups: { kind: typeof blocks[number]['kind']; entries: typeof blocks }[] = []
  for (const block of blocks) {
    const previous = groups.at(-1)
    if (block.kind !== 'paragraph' && previous?.kind === block.kind) previous.entries.push(block)
    else groups.push({ kind: block.kind, entries: [block] })
  }
  const line = (block: typeof blocks[number]) => block.runs.map((run, index) => {
    const className = [run.marks.includes('bold') && 'font-bold', run.marks.includes('italic') && 'italic', run.marks.includes('underline') && 'underline'].filter(Boolean).join(' ')
    const href = secureHref(run.href)
    return href ? <a key={index} href={href} target="_blank" rel="noopener noreferrer" className={`${className} text-primary underline`}>{run.text}</a>
      : <span key={index} className={className}>{run.text}</span>
  })
  return <div className="mt-4 space-y-3 whitespace-pre-wrap [overflow-wrap:anywhere]">
    {groups.map(({ kind, entries }, index) => {
      if (kind === 'paragraph') return <p key={index}>{line(entries[0])}</p>
      const List = kind === 'ordered_item' ? 'ol' : 'ul'
      return <List key={index} className={`${kind === 'ordered_item' ? 'list-decimal' : 'list-disc'} ps-6`}>{entries.map((block, item) => <li key={item}>{line(block)}</li>)}</List>
    })}
  </div>
}

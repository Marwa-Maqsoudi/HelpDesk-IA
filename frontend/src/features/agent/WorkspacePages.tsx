import { Activity as ActivityIcon, BookOpen, CircleCheck, ChevronRight, Clock, Eye, EyeOff, FileText, Globe2, LockKeyhole, Mail, Monitor, Moon, Palette, Search, ShieldCheck, SlidersHorizontal, Sparkles, Sun, UserRound } from 'lucide-react'
import { FeedbackPreferences } from '@/features/notifications/FeedbackPreferences'
import { NotificationCenter } from '@/features/notifications/NotificationCenter'
import { StatCard } from '@/components/common/StatCard'
import { ticketReference, useAgent, useDate, useRecordLabel } from './hooks'
import { lazy, Suspense, useRef, useState, useSyncExternalStore } from 'react'
import { useMutation, useQueries, useQuery } from '@tanstack/react-query'
import { Link, useLocation } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { LoadingSpinner } from '@/components/common/LoadingSpinner'
import { Dialog, DialogContent, DialogDescription, DialogTitle } from '@/components/ui/dialog'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useThemeStore } from '@/stores/themeStore'
import { resolveLanguage, setLanguage } from '@/locales/i18n'
import './agent-account.css'
import { useAuthStore } from '@/stores/authStore'
import { agentKey, agentRequest, type Document, type Retrieval, type Statistics, type Ticket } from './api'
import { Empty, Pager, Panel, QueryError, TimelineMark } from './shared'
import { Source } from './Source'

const PersonalCharts = lazy(() => import('./PersonalCharts'))

export function Knowledge() {
  const { t } = useTranslation('agent')
  const scope = useAgent()
  const date = useDate()
  const record = useRecordLabel()
  const [page, setPage] = useState(0)
  const [selected, setSelected] = useState<number>()
  const path = `/organizations/${scope.org}/knowledge`
  const documents = useQuery({
    queryKey: [...agentKey(scope), 'documents', page],
    queryFn: ({ signal }) => agentRequest<Document[]>(scope, 'GET', path + '/documents', { signal, params: { skip: page * 10, limit: 11 } }),
  })
  const detail = useQuery({
    queryKey: [...agentKey(scope), 'document', selected], enabled: selected !== undefined,
    queryFn: ({ signal }) => agentRequest<Document>(scope, 'GET', path + '/documents/' + selected, { signal }),
  })
  const search = useMutation({
    gcTime: 0,
    mutationFn: (question: string) => agentRequest<Retrieval[]>(scope, 'POST', path + '/search', { data: { question, limit: 5 } }),
  })
  return <><header><h1>{t('knowledge')}</h1><p>{t('knowledgeIntro')}</p></header>
    <Panel title={t('knowledgeSearch')} icon={<Search />}>
      <form className="agent-actions agent-semantic-search" onSubmit={(event) => {
        event.preventDefault()
        const question = String(new FormData(event.currentTarget).get('question') ?? '').trim()
        if (question) search.mutate(question)
      }}>
        <div className="agent-field-icon"><Search size={16} /><Input name="question" aria-label={t('knowledgeSearch')} placeholder={t('knowledgeSearch')} maxLength={2000} required /></div>
        <Button type="submit" disabled={search.isPending}>{t('search')}</Button>
      </form>
      {search.isPending && <LoadingSpinner />}
      {search.error && <QueryError error={search.error} />}
      {search.data?.length === 0 && <Empty />}
      {search.data?.map((item) => <div className="agent-source-result" key={item.chunk_id}><Source name={item.document_name} page={item.page_number} section={item.section_title} text={item.content} score={item.score} /><Button variant="ghost" onClick={() => setSelected(item.document_id)}>{t('documentDetails')}</Button></div>)}
    </Panel>
    <Panel title={t('documents')} icon={<BookOpen />}>
      {documents.error && <QueryError error={documents.error} retry={documents.refetch} />}
      {documents.isPending && <LoadingSpinner />}
      {documents.data?.length === 0 && <Empty />}
      <ul className="agent-cards">{documents.data?.slice(0, 10).map((doc) =>
        <li key={doc.id} className="agent-document">
          <FileText size={20} /><span className="agent-document-badge" data-ready={doc.status === 'ready' && !doc.quota_suspended}>{record(doc.quota_suspended ? 'quota_suspended' : doc.status)}</span>
          <button className="agent-subject" onClick={() => setSelected(doc.id)}>{doc.filename}</button>
          <p>{doc.file_type?.toUpperCase()} · {date(doc.updated_at)}</p>
        </li>
      )}</ul>
      <Dialog open={selected !== undefined} onOpenChange={(open) => { if (!open) setSelected(undefined) }}>
        <DialogContent><DialogTitle>{detail.data?.filename ?? t('documentDetails')}</DialogTitle>
          <DialogDescription>{t('documentMetadataOnly')}</DialogDescription>
          {detail.isPending && <LoadingSpinner />}{detail.error && <QueryError error={detail.error} retry={detail.refetch} />}
          {detail.data && <div className="agent-stack"><p>{detail.data.file_type.toUpperCase()} · {Math.ceil(detail.data.file_size / 1024)} KiB</p>
            <p>{record(detail.data.quota_suspended ? 'quota_suspended' : detail.data.status)} · {date(detail.data.updated_at)}</p>
          </div>}
        </DialogContent>
      </Dialog>
      <Pager page={page + 1} count={Math.min(10, documents.data?.length ?? 0)} previous={page > 0 ? () => setPage(page - 1) : undefined} next={(documents.data?.length ?? 0) > 10 ? () => setPage(page + 1) : undefined} />
    </Panel>
  </>
}

export function Activity() {
  const { t } = useTranslation('agent')
  const scope = useAgent()
  const date = useDate()
  const record = useRecordLabel()
  const [days, setDays] = useState(30)
  const [kind, setKind] = useState<'all' | 'ticketEvents' | 'aiEvents'>('all')
  const end = new Date()
  end.setUTCDate(end.getUTCDate() + 1)
  const start = new Date(end)
  start.setUTCDate(start.getUTCDate() - days)
  const period = { start: start.toISOString().slice(0, 10), end: end.toISOString().slice(0, 10) }
  const activity = useQuery({
    queryKey: [...agentKey(scope), 'activity', period],
    queryFn: ({ signal }) => agentRequest<Statistics>(scope, 'GET', '/me/ticket-statistics', { signal, params: { ...period, limit: 10 } }),
  })
  const events = activity.data?.recent_activity ?? []
  const subjects = useTicketSubjects(events.map((item) => item.ticket_id))
  const isAI = (event: string) => /^(answer_|processing_|classified$|retrieved$)/.test(event)
  const filtered = events.filter((item) => kind === 'all' || (isAI(item.kind) === (kind === 'aiEvents')))
  return <><header className="agent-heading"><h1>{t('activity')}</h1>
    <select aria-label={t('period')} value={days} onChange={(event) => setDays(Number(event.target.value))}>
      {[7, 30, 90].map((value) => <option value={value} key={value}>{t('days', { count: value })}</option>)}
    </select></header>
  {activity.data && <div className="agent-metrics agent-activity-metrics">
    <StatCard label={t('historicalTotal')} value={activity.data.tickets.total} icon={<ActivityIcon />} />
    <StatCard label={t('decisions')} value={activity.data.advanced?.ai.reviewed ?? '—'} icon={<Sparkles />} />
    <StatCard label={t('resolutionTime')} value={activity.data.advanced?.resolution.average_seconds != null
      ? t('durationMinutes', { minutes: Math.round(activity.data.advanced.resolution.average_seconds / 60) }) : '—'}
      detail={activity.data.advanced ? t('sampleCount', { count: activity.data.advanced.resolution.samples }) : t('proOnly')} icon={<Clock />} />
  </div>}
  {activity.data?.advanced && <Suspense fallback={<LoadingSpinner />}><PersonalCharts data={activity.data.advanced} /></Suspense>}
  <Panel title={t('recentActivity')} icon={<ActivityIcon />}>
    <div className="agent-view-switch"><p>{t('recentScope')}</p>{(['all', 'ticketEvents', 'aiEvents'] as const).map((value) =>
      <Button key={value} variant={kind === value ? 'primary' : 'ghost'} aria-pressed={kind === value} onClick={() => setKind(value)}>{t(value)}</Button>)}</div>
    {activity.error && <QueryError error={activity.error} retry={activity.refetch} />}
    {activity.isPending && <LoadingSpinner />}
    {activity.data && filtered.length === 0 && <Empty />}
    <ul className="agent-timeline">{filtered.map((item, index) =>
      <li className="agent-activity-event" key={`${item.ticket_id}-${item.at}-${index}`}><TimelineMark kind={item.kind} />
        <div><strong>{record(item.kind)}</strong><p>{subjects.get(item.ticket_id)}</p>
          <Link className="agent-reference" to={`/agent/tickets/${item.ticket_id}`}>{ticketReference(item.ticket_id)} <ChevronRight size={14} /></Link></div>
        <time dateTime={item.at}>{date(item.at)}</time>
      </li>
    )}</ul>
  </Panel></>
}

export function Notifications() {
  return <NotificationCenter base="/agent" />
}

const narrowSettings = '(max-width: 640px)'
function watchSettingsLayout(onChange: () => void) {
  const media = window.matchMedia(narrowSettings)
  media.addEventListener('change', onChange)
  return () => media.removeEventListener('change', onChange)
}

export function Settings({ roleName, horizontal = false, platform = false }: { roleName?: string; horizontal?: boolean; platform?: boolean }) {
  const { t } = useTranslation('agent')
  const scope = useAgent()
  const profile = useAuthStore((s) => s.session?.profile)
  const organization = useAuthStore((s) => s.workspace?.name)
  const narrow = useSyncExternalStore(watchSettingsLayout, () => window.matchMedia(narrowSettings).matches, () => false)
  const changeName = useMutation({
    gcTime: 0,
    mutationFn: (fullName: string) => agentRequest<{ id: number; full_name: string }>(scope, 'PATCH', `/users/${scope.user}`, {
      data: { full_name: fullName },
    }),
    onSuccess: (updated) => {
      const { session } = useAuthStore.getState()
      if (session?.token === scope.token && session.profile.id === updated.id) {
        useAuthStore.setState({ session: { ...session, profile: { ...session.profile, full_name: updated.full_name } } })
      }
    },
  })
  const { key } = useLocation()
  const initials = profile?.full_name.trim().split(/\s+/).slice(0, 2).map((part) => part[0]).join('').toUpperCase()
  return <section className="agent-account agent-settings">
    <header className="agent-account-heading"><h1>{t('settings')}</h1><p>{t('settingsIntro')}</p></header>
    <Tabs key={key} className={horizontal ? 'org-settings-layout' : 'agent-settings-layout'} defaultValue="profile" orientation={horizontal || narrow ? 'horizontal' : 'vertical'}>
      <TabsList className="agent-settings-nav" aria-label={t('settings')}>
        <TabsTrigger value="profile"><UserRound />{t('profile')}</TabsTrigger>
        <TabsTrigger value="preferences"><SlidersHorizontal />{t('preferences')}</TabsTrigger>
        <TabsTrigger value="security"><ShieldCheck />{t('security')}</TabsTrigger>
      </TabsList>
      <TabsContent id="my-profile" className="agent-settings-content" value="profile">
        <Panel title={t('personalInformation')} icon={<UserRound />}>
          <div className="agent-settings-identity">
            <span className="agent-avatar" aria-hidden="true">{initials}</span>
            <div><strong>{profile?.full_name}</strong><p>{!platform && <>{organization} · </>}{roleName ?? t('role')}</p></div>
          </div>
          <form className="agent-settings-form" key={profile?.full_name} onSubmit={(event) => {
            event.preventDefault()
            const name = String(new FormData(event.currentTarget).get('name') ?? '').trim()
            if (!changeName.isPending && name.length >= 2 && name !== profile?.full_name) changeName.mutate(name)
          }}>
            <label>{t('fullName')}<Input name="name" required minLength={2} maxLength={150} defaultValue={profile?.full_name} autoComplete="name" /></label>
            <label>{t('emailAddress')}<span className="agent-readonly-field"><Mail /><Input readOnly value={profile?.email ?? ''} /><LockKeyhole /></span></label>
            {!platform && <label>{t('organization')}<span className="agent-readonly-field"><Globe2 /><Input readOnly value={organization ?? ''} /><LockKeyhole /></span></label>}
            {changeName.error && <div className="agent-form-wide"><QueryError error={changeName.error} /></div>}
            {changeName.isSuccess && <p className="agent-form-wide" role="status">{t('updatedSuccessfully')}</p>}
            <div className="agent-form-wide agent-form-actions"><Button type="submit" disabled={changeName.isPending}>{t('saveChanges')}</Button></div>
          </form>
        </Panel>
      </TabsContent>
      <TabsContent className="agent-settings-content" value="preferences">
        <FeedbackPreferences />
        <Panel title={t('appearance')} icon={<Palette />}><ThemeCards /></Panel>
        <Panel title={t('language')} icon={<Globe2 />}><LanguageCards /></Panel>
      </TabsContent>
      <TabsContent className="agent-settings-content" value="security"><PasswordSettings /></TabsContent>
    </Tabs>
  </section>
}

function PasswordSettings() {
  const { t } = useTranslation('agent')
  const scope = useAgent()
  const [passwordError, setPasswordError] = useState(false)
  const [saving, setSaving] = useState(false)
  const [match, setMatch] = useState<boolean>()
  const busy = useRef(false)
  return <Panel title={t('password')} icon={<ShieldCheck />}>
    <p>{t('securityIntro')}</p>
    <form className="agent-settings-form" onChange={(event) => {
      const data = new FormData(event.currentTarget)
      setMatch(data.get('confirm') ? data.get('next') === data.get('confirm') : undefined)
    }} onSubmit={async (event) => {
      event.preventDefault()
      if (busy.current) return
      const form = event.currentTarget
      const data = new FormData(form)
      const same = data.get('next') === data.get('confirm')
      setMatch(same)
      if (!same) return
      busy.current = true
      setSaving(true)
      setPasswordError(false)
      try {
        await agentRequest(scope, 'PATCH', `/users/${scope.user}/password`, { data: { current_password: data.get('current'), new_password: data.get('next') } })
        form.reset()
        const store = useAuthStore.getState()
        if (store.session?.token === scope.token) store.clear(true)
      } catch {
        setPasswordError(true)
      } finally {
        busy.current = false
        setSaving(false)
      }
    }}>
      <div className="agent-form-wide"><PasswordField name="current" label={t('currentPassword')} autoComplete="current-password" /></div>
      <PasswordField name="next" label={t('newPassword')} autoComplete="new-password" description="agent-password-rules" />
      <PasswordField name="confirm" label={t('confirmPassword')} autoComplete="new-password" description={match === undefined ? undefined : 'agent-password-match'} invalid={match === false} />
      <p id="agent-password-rules">{t('passwordRules')}</p>
      {match !== undefined && <p id="agent-password-match" role="status" data-match={match}>{t(match ? 'passwordMatch' : 'passwordMismatch')}</p>}
      <div className="agent-form-wide agent-security-info"><ShieldCheck size={18} aria-hidden="true" /><p>{t('passwordSignIn')}</p></div>
      {passwordError && <p className="agent-form-wide" role="alert">{t('passwordError')}</p>}
      <div className="agent-form-wide agent-form-actions"><Button type="submit" disabled={saving}>{t('updatePassword')}</Button></div>
    </form>
  </Panel>
}

function PasswordField({ label, name, autoComplete, description, invalid }: {
  label: string; name: string; autoComplete: string; description?: string; invalid?: boolean
}) {
  const { t } = useTranslation('agent')
  const [visible, setVisible] = useState(false)
  return <div><label htmlFor={`agent-password-${name}`}>{label}</label>
    <span className="agent-password">
      <Input id={`agent-password-${name}`} name={name} type={visible ? 'text' : 'password'} placeholder={label} autoComplete={autoComplete}
        aria-describedby={description} aria-invalid={invalid} required minLength={8} maxLength={128} />
      <Button className="agent-icon-button" variant="ghost" aria-label={visible ? t('hidePassword') : t('showPassword')} aria-pressed={visible}
        title={visible ? t('hidePassword') : t('showPassword')} onClick={() => setVisible(!visible)}>
        {visible ? <EyeOff /> : <Eye />}
      </Button>
    </span>
  </div>
}

function useTicketSubjects(ids: number[], cacheScope?: readonly unknown[]) {
  const scope = useAgent()
  const unique = [...new Set(ids)]
  const results = useQueries({ queries: unique.map((id) => ({
    queryKey: [...(cacheScope ?? agentKey(scope)), 'ticket', id],
    queryFn: ({ signal }: { signal: AbortSignal }) => agentRequest<Ticket>(scope, 'GET', '/tickets/' + id, { signal }),
  })) })
  return new Map(unique.flatMap((id, index) => results[index].isSuccess ? [[id, results[index].data.subject]] : []))
}

function ThemeCards() {
  const { t } = useTranslation('theme')
  const preference = useThemeStore((state) => state.preference)
  const select = useThemeStore((state) => state.setPreference)
  const icons = { light: Sun, dark: Moon, system: Monitor }
  return <div className="agent-settings-themes" role="group" aria-label={t('preference')}>
    {(['light', 'dark', 'system'] as const).map((mode) => {
      const Icon = icons[mode]
      return <Button key={mode} variant="outline" aria-pressed={mode === preference} onClick={() => select(mode)}>
        <ThemePreview mode={mode} />
        <span className="agent-theme-caption"><Icon />{t(mode)}{mode === preference && <CircleCheck className="agent-selected-icon" />}</span>
      </Button>
    })}
  </div>
}

function ThemePreview({ mode }: { mode: 'light' | 'dark' | 'system' }) {
  return <span className="agent-preview" data-mode={mode} aria-hidden="true">
    {(mode === 'system' ? ['light', 'dark'] : [mode]).map((theme) => <span key={theme} data-palette={theme} className="agent-preview-window">
      <span className="agent-preview-rail"><i /><i /><i /><i /></span>
      <span className="agent-preview-screen">
        <span className="agent-preview-top"><i /><i /></span>
        <span className="agent-preview-kpis"><i /><i /><i /></span>
        <svg className="agent-preview-chart" viewBox="0 0 120 36" preserveAspectRatio="none">
          <path d="M0 10H120M0 21H120M0 32H120" fill="none" stroke="currentColor" strokeWidth=".55" />
          <path d="M0 29 20 23 39 25 60 9 82 14 101 6 120 4" fill="none" stroke="#2563eb" strokeWidth="2" />
          <path d="M0 33 20 32 39 26 60 28 82 19 101 22 120 13" fill="none" stroke="#ff1744" strokeWidth="2" />
        </svg>
      </span>
    </span>)}
  </span>
}

function LanguageCards() {
  const { t, i18n } = useTranslation('agent')
  const language = resolveLanguage(i18n.resolvedLanguage)
  return <div className="agent-settings-languages" role="group" aria-label={t('language')}>
    {([['en', 'English'], ['fr', 'Français']] as const).map(([code, label]) =>
      <Button variant="outline" key={code} aria-pressed={language === code} onClick={() => void setLanguage(code)}>
        <span className="agent-language-code">{code.toUpperCase()}</span><span lang={code}>{label}</span>
        {language === code && <CircleCheck className="agent-selected-icon" />}
      </Button>
    )}
  </div>
}

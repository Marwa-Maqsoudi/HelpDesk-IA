import { useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Activity, Bell, BookOpen, Building2, ChevronDown, House, LogOut, Menu, PanelLeft, Settings, Ticket } from 'lucide-react'
import { Link, Navigate, NavLink, Outlet, useLocation, useMatch } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { LanguageSelector } from '@/components/common/LanguageSelector'
import { Logo } from '@/components/common/Logo'
import { LoadingSpinner } from '@/components/common/LoadingSpinner'
import { ThemeSelector } from '@/components/common/ThemeSelector'
import { Button } from '@/components/ui/button'
import { getMembership } from '@/services/api/auth'
import { ApiError } from '@/services/api/errors'
import { expireIfCurrent, sessionSignal, useAuthStore } from '@/stores/authStore'
import { agentKey, agentRequest, type Notices, type Scope } from './api'
import { QueryError } from './shared'
import './agent.css'

const links = [
  ['dashboard', House], ['tickets', Ticket], ['knowledge', BookOpen],
  ['activity', Activity], ['notifications', Bell], ['settings', Settings],
] as const

export function AgentLayout() {
  const session = useAuthStore((s) => s.session)
  const workspace = useAuthStore((s) => s.workspace)
  if (!session) return null
  if (session.platform) return <Navigate to="/403" replace />
  if (!workspace) return <Navigate to="/select-organization" replace />
  if (workspace.role !== 'member') return <Navigate to="/403" replace />
  return <AuthorizedWorkspace key={workspace.id} scope={{ token: session.token, org: workspace.id, user: session.profile.id }}
    name={workspace.name} profile={session.profile.full_name} />
}

function AuthorizedWorkspace({ scope, name, profile }: { scope: Scope; name: string; profile: string }) {
  const membership = useQuery({
    queryKey: [...agentKey(scope), 'membership'],
    queryFn: async ({ signal }) => {
      try {
        const result = await getMembership(scope.token, scope.org, scope.user, sessionSignal(signal))
        if (result.role !== 'member') throw new ApiError('forbidden', 403)
        return result
      } catch (error) {
        expireIfCurrent(error, scope.token)
        throw error
      }
    },
    retry: false, refetchInterval: 60_000,
  })
  if (membership.error instanceof ApiError && [403, 404].includes(membership.error.status ?? 0)) return <Navigate to="/403" replace />
  if (membership.isError) return <QueryError error={membership.error} retry={membership.refetch} />
  if (!membership.data) return <LoadingSpinner />
  return <DashboardLayout scope={scope} organization={name} profile={profile} />
}

function DashboardLayout({ scope, organization, profile }: { scope: Scope; organization: string; profile: string }) {
  const { t } = useTranslation('agent')
  const location = useLocation()
  const dashboardIndex = useMatch('/agent')
  const [openPath, setOpenPath] = useState('')
  const [condensed, setCondensed] = useState(false)
  const menuButton = useRef<HTMLButtonElement>(null)
  const open = openPath === location.pathname
  const clear = useAuthStore((s) => s.clear)
  const canSwitch = useAuthStore((s) => (s.session?.workspaces.length ?? 0) > 1)
  const organizationUnread = useQuery({
    queryKey: [...agentKey(scope), 'notices', 'count'],
    queryFn: ({ signal }) => agentRequest<Notices>(scope, 'GET', '/notifications', { signal, params: { scope: 'organization', limit: 1 } }),
    refetchInterval: 60_000,
  }).data?.unread_count
  const personalUnread = useQuery({
    queryKey: [...agentKey(scope), 'notices', 'personal-count'],
    queryFn: ({ signal }) => agentRequest<Notices>(scope, 'GET', '/notifications', { signal, params: { scope: 'personal', organization_id: undefined, limit: 1 } }),
    refetchInterval: 60_000,
  }).data?.unread_count
  const unread = (organizationUnread ?? 0) + (personalUnread ?? 0)
  return <div className="agent-shell" data-condensed={condensed}>
    <a href="#agent-main" className="sr-only focus:not-sr-only">{t('skip')}</a>
    <header className="agent-top">
      <Button variant="ghost" ref={menuButton} className="agent-menu" aria-label={t('menu')} aria-controls="agent-navigation" aria-expanded={open}
        onClick={() => setOpenPath(open ? '' : location.pathname)}><Menu /></Button>
      <Button variant="ghost" className="agent-condense" aria-label={t('menu')} aria-controls="agent-navigation" aria-expanded={!condensed}
        onClick={() => setCondensed(!condensed)}><PanelLeft /></Button>
      {canSwitch ? <Link className="agent-organization" to="/select-organization"><Building2 size={17} /><span>{organization}</span><ChevronDown size={15} /></Link>
        : <span className="agent-organization"><Building2 size={17} /><span>{organization}</span></span>}
      <div className="agent-tools">
        <Link className="agent-bell" to="/agent/notifications" aria-label={t('notifications')}><Bell size={19} />{Boolean(unread) && <sup>{unread}</sup>}</Link>
        <ThemeSelector compact />
        <LanguageSelector compact />
      </div>
    </header>
    <aside id="agent-navigation" className="agent-sidebar" data-open={open} onKeyDown={(event) => {
      if (event.key === 'Escape' && open) { setOpenPath(''); menuButton.current?.focus() }
    }}>
      <Link to="/agent"><Logo className="agent-logo" /><Logo variant="symbol" className="agent-logo-symbol" /></Link>
      <p className="agent-sidebar-caption">{t('workspace')}</p>
      <nav aria-label={t('menu')}>
        {links.map(([label, Icon]) => <NavLink key={label} to={label === 'dashboard' && dashboardIndex ? '/agent' : `/agent/${label}`}
          end={label === 'dashboard'} aria-label={t(label)} title={t(label)} onClick={() => setOpenPath('')}>
          <Icon size={19} /><span>{t(label)}</span>{label === 'notifications' && Boolean(unread) && <span className="agent-nav-count">{unread}</span>}
        </NavLink>)}
      </nav>
      <div className="agent-profile">
        <Link to="/agent/settings" title={profile} aria-label={t('profile')}><span className="agent-avatar">{profile.trim().slice(0, 2).toUpperCase()}</span>
          <span className="agent-profile-name"><strong title={profile}>{profile}</strong><small>{t('role')}</small></span></Link>
        <Button variant="ghost" aria-label={t('logout')} title={t('logout')} onClick={() => clear(false, true)}><LogOut /><span>{t('logout')}</span></Button>
      </div>
    </aside>
    <main id="agent-main" className="agent-main" tabIndex={-1}><Outlet context={scope} /></main>
  </div>
}


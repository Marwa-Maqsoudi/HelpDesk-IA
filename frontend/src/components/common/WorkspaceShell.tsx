import { useState, type ReactNode } from 'react'
import { Building2, ChevronDown, LogOut, Menu, PanelLeft, Settings, UserRound, X, type LucideIcon } from 'lucide-react'
import { Link, NavLink, useMatch } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { ProfileIdentity } from '@/components/common/ProfileIdentity'
import { Logo } from '@/components/common/Logo'
import { LanguageSelector } from '@/components/common/LanguageSelector'
import { ThemeSelector } from '@/components/common/ThemeSelector'
import { Button } from '@/components/ui/button'
import { Dialog } from 'radix-ui'
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator, DropdownMenuTrigger } from '@/components/ui/dropdown-menu'
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip'
import { useAuthStore } from '@/stores/authStore'
import { InboxProvider } from '@/features/notifications/InboxProvider'
import { InboxBell } from '@/features/notifications/NotificationCenter'
import { useInbox, type InboxScope } from '@/features/notifications/inbox'
import './workspace-shell.css'

const preferenceKey = 'helpdesk-ia.workspace.sidebar-collapsed'

type Props = {
  kind: 'agent' | 'organization' | 'admin'
  organization: string
  profile?: string
  role: string
  inbox: InboxScope
  links: ReadonlyArray<readonly [string, LucideIcon]>
  children: ReactNode
}

export function WorkspaceShell({ inbox, ...props }: Props) {
  return <InboxProvider key={inbox.user + ':' + inbox.org} scope={inbox}><WorkspaceFrame {...props} /></InboxProvider>
}

function WorkspaceFrame({ kind, organization, profile = '', role, links, children }: Omit<Props, 'inbox'>) {
  const { count } = useInbox()
  const unread = count ?? 0
  const { t } = useTranslation(kind === 'admin' ? 'platform' : kind)
  const { t: common } = useTranslation('common')
  const { t: shared } = useTranslation('organization')
  const base = '/' + kind
  const index = useMatch(base)
  const [drawer, setDrawer] = useState(false)
  const [collapsed, setCollapsed] = useState(() => {
    try { return localStorage.getItem(preferenceKey) === 'true' } catch { return false }
  })
  const clear = useAuthStore((s) => s.clear)
  const canSwitch = useAuthStore((s) => (s.session?.workspaces.length ?? 0) > 1) && kind !== 'admin'

  function navigation(compact: boolean) {
    return <nav aria-label={t('workspace')}>{links.map(([slug, Icon]) => {
      const link = <NavLink to={slug === 'dashboard' && index ? base : base + '/' + slug}
        end={slug === 'dashboard'} aria-label={t(slug, { defaultValue: slug })} onClick={() => setDrawer(false)}>
        <Icon size={19} aria-hidden="true" /><span className="workspace-nav-label">{t(slug, { defaultValue: slug })}</span>
        {slug === 'notifications' && unread > 0 && <b className="workspace-count" aria-hidden="true">{unread > 99 ? '99+' : unread}</b>}
      </NavLink>
      return compact ? <Tooltip key={slug}><TooltipTrigger asChild>{link}</TooltipTrigger>
        <TooltipContent side="right">{t(slug, { defaultValue: slug })}</TooltipContent></Tooltip> : <div key={slug}>{link}</div>
    })}</nav>
  }

  function account(compact: boolean) {
    return <DropdownMenu>
      <DropdownMenuTrigger asChild><button type="button" className="workspace-profile" aria-label={shared('accountMenu')} title={profile}>
        <ProfileIdentity name={profile} role={role} compact={compact} />
        {!compact && <ChevronDown size={15} aria-hidden="true" />}
      </button></DropdownMenuTrigger>
      <DropdownMenuContent align="start" side="top" className="w-56">
        <div className="px-3 py-2 break-words"><strong className="block text-sm">{profile}</strong><small className="text-muted-foreground">{role}</small></div>
        <DropdownMenuSeparator />
        <DropdownMenuItem asChild><Link to={base + '/settings#my-profile'} onClick={() => setDrawer(false)}><UserRound size={16} />{shared('myProfile')}</Link></DropdownMenuItem>
        <DropdownMenuItem asChild><Link to={base + '/settings'} onClick={() => setDrawer(false)}><Settings size={16} />{t('settings')}</Link></DropdownMenuItem>
        {canSwitch && <DropdownMenuItem asChild><Link to="/select-organization"><Building2 size={16} />{shared('switchWorkspace')}</Link></DropdownMenuItem>}
        <DropdownMenuSeparator />
        <DropdownMenuItem onSelect={() => clear(false, true)}><LogOut size={16} />{t('logout')}</DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  }

  const tenant = <><Building2 size={17} aria-hidden="true" /><span>{organization}</span>{canSwitch && <ChevronDown size={14} aria-hidden="true" />}</>
  return <div className={kind === 'agent' ? 'agent-shell workspace-shell' : 'org-shell workspace-shell'} data-workspace-collapsed={collapsed} data-workspace-kind={kind}>
    <a href="#workspace-main" className="sr-only focus:not-sr-only">{t('skip')}</a>
    <aside id="workspace-sidebar" className="workspace-sidebar">
      <Link to={base}><Logo variant={collapsed ? 'symbol' : 'horizontal'} className="workspace-logo" /></Link>
      <TooltipProvider>{navigation(collapsed)}</TooltipProvider>
      {account(collapsed)}
    </aside>
    <header className="workspace-top">
      <Dialog.Root open={drawer} onOpenChange={setDrawer}>
        <Dialog.Trigger asChild><Button className="workspace-hamburger" variant="ghost" aria-label={shared('workspaceNavigation')}><Menu /></Button></Dialog.Trigger>
        <Dialog.Portal>
          <Dialog.Overlay className="workspace-drawer-overlay" />
          <Dialog.Content className="workspace-drawer" aria-describedby={undefined}>
            <Dialog.Title>{t('workspace')}</Dialog.Title>
            <Dialog.Close asChild><Button className="workspace-drawer-close" variant="ghost" aria-label={common('close')}><X /></Button></Dialog.Close>
            {navigation(false)}
            {account(false)}
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>
      <Button className="workspace-collapse" variant="ghost" aria-label={shared('workspaceSidebar')} aria-controls="workspace-sidebar"
        aria-expanded={!collapsed} onClick={() => {
          setCollapsed(!collapsed)
          try { localStorage.setItem(preferenceKey, String(!collapsed)) } catch { /* Preference remains available for the session. */ }
        }}><PanelLeft /></Button>
      {canSwitch ? <Link to="/select-organization" className="workspace-tenant" title={organization}>{tenant}</Link>
        : <span className="workspace-tenant" title={organization}>{tenant}</span>}
      <div className="workspace-tools">
        <InboxBell base={base} />
        <ThemeSelector compact /><LanguageSelector compact />
      </div>
    </header>
    <main id="workspace-main" className={kind === 'agent' ? 'agent-main workspace-main' : 'org-main workspace-main'} tabIndex={-1}>{children}</main>
  </div>
}

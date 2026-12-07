import { useQuery } from '@tanstack/react-query'
import { Navigate, Outlet } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { Activity, BarChart3, Bell, Building2, ClipboardList, CreditCard, House, Receipt, ScrollText, Users } from 'lucide-react'
import { WorkspaceShell } from '@/components/common/WorkspaceShell'
import { useAuthStore } from '@/stores/authStore'
import { platformKey, platformRequest, type PlatformScope } from './api'
import '@/features/organization/workspace.css'
import './admin.css'

const adminLinks = [['dashboard', House], ['requests', ClipboardList], ['organizations', Building2], ['users', Users],
  ['subscriptions', CreditCard], ['transactions', Receipt], ['analytics', BarChart3], ['system-health', Activity],
  ['audit-logs', ScrollText], ['notifications', Bell]] as const

export function AdminLayout() {
  const session = useAuthStore((s) => s.session)
  if (!session?.platform) return <Navigate to="/403" replace />
  return <PlatformShell key={session.profile.id} scope={{ token: session.token, user: session.profile.id }} name={session.profile.full_name} />
}

function PlatformShell({ scope, name }: { scope: PlatformScope; name: string }) {
  const { t } = useTranslation('platform')
  const unread = useQuery({ queryKey: [...platformKey(scope), 'unread'],
    queryFn: ({ signal }) => platformRequest<{ unread_count: number }>(scope, '/notifications', { scope: 'platform', limit: 1 }, { signal }),
    refetchInterval: 60_000, retry: false })
  return <WorkspaceShell kind="admin" organization={t('workspace')} profile={name} role={t('platformRole')} unread={unread.data?.unread_count ?? 0} links={adminLinks}>
    <Outlet context={scope} />
  </WorkspaceShell>
}

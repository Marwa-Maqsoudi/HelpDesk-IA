import { useTranslation } from 'react-i18next'
import { WorkspaceShell } from '@/components/common/WorkspaceShell'
import { useQuery } from '@tanstack/react-query'
import { Activity, Bell, BookOpen, House, Settings, Ticket } from 'lucide-react'
import { Navigate, Outlet } from 'react-router-dom'
import { LoadingSpinner } from '@/components/common/LoadingSpinner'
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
  return <WorkspaceShell kind="agent" organization={organization} profile={profile} role={t('role')} unread={unread} links={links}>
    <Outlet context={scope} />
  </WorkspaceShell>
}

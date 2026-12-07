import { useTranslation } from 'react-i18next'
import { WorkspaceShell } from '@/components/common/WorkspaceShell'
import { useQuery } from '@tanstack/react-query'
import { Navigate, Outlet } from 'react-router-dom'
import { BarChart3, Bell, BookOpen, Building2, CreditCard, Receipt, House, Sparkles, Ticket, Users } from 'lucide-react'
import { LoadingSpinner } from '@/components/common/LoadingSpinner'
import { QueryError } from '@/features/agent/shared'
import { getMembership } from '@/services/api/auth'
import { ApiError } from '@/services/api/errors'
import { expireIfCurrent, sessionSignal, useAuthStore } from '@/stores/authStore'
import { orgPath, request, type Context, type Subscription, type Org } from './api'
import './workspace.css'

const nav = [['dashboard', House], ['tickets', Ticket], ['team', Users], ['knowledge', BookOpen],
  ['ai-activity', Sparkles], ['analytics', BarChart3], ['subscription', CreditCard], ['payments', Receipt], ['profile', Building2], ['notifications', Bell]] as const

export function OrganizationLayout() {
  const session = useAuthStore((s) => s.session)
  const workspace = useAuthStore((s) => s.workspace)
  if (!session) return null
  if (session.platform) return <Navigate to="/403" replace />
  if (!workspace) return <Navigate to="/select-organization" replace />
  if (workspace.role === 'member') return <Navigate to="/403" replace />
  return <OrganizationGuard key={workspace.id} scope={{ token: session.token, org: workspace.id, user: session.profile.id, role: workspace.role, name: workspace.name }} />
}

function OrganizationGuard({ scope }: { scope: Context }) {
  const check = useQuery({
    queryKey: ['private', 'organization', scope.org, scope.user, 'access'],
    queryFn: async ({ signal }) => {
      try {
        const member = await getMembership(scope.token, scope.org, scope.user, sessionSignal(signal))
        if (member.role === 'member') throw new ApiError('forbidden', 403)
        const [subscription, organization] = await Promise.all([
          request<Subscription>(scope, 'GET', orgPath(scope.org) + '/subscription', { signal }),
          request<Org>(scope, 'GET', orgPath(scope.org), { signal }),
        ])
        if (subscription.membership_suspended || !organization.is_active) throw new ApiError('forbidden', 403)
        return { role: member.role, name: organization.name }
      } catch (error) {
        expireIfCurrent(error, scope.token)
        throw error
      }
    },
    retry: false, refetchInterval: 60_000, refetchOnWindowFocus: true,
  })
  if (check.error instanceof ApiError && [403, 404].includes(check.error.status ?? 0)) return <Navigate to="/403" replace />
  if (check.error) return <QueryError error={check.error} retry={check.refetch} />
  if (!check.data) return <LoadingSpinner />
  return <OrganizationShell key={check.data.role} scope={{ ...scope, ...check.data }} />
}

function OrganizationShell({ scope }: { scope: Context }) {
  const { t } = useTranslation('organization')
  const profile = useAuthStore((s) => s.session?.profile.full_name)
  return <WorkspaceShell kind="organization" organization={scope.name} profile={profile} role={t(scope.role)} inbox={scope} links={scope.role === 'owner' ? nav : nav.filter(([route]) => route !== 'payments')}>
    <Outlet context={scope} />
  </WorkspaceShell>
}

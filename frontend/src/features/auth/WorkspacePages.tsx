import { Link, Navigate, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { Building2, MailCheck, ShieldAlert } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { getMembership, type Role } from '@/services/api/auth'
import { expireIfCurrent, sessionSignal, useAuthStore } from '@/stores/authStore'
import { AuthError, AuthHeading } from './AuthFields'
import { useSubmission } from './useSubmission'

const destination = (role: Role) => role === 'member' ? '/agent' : '/organization'

export function RequireAuth() {
  const session = useAuthStore((state) => state.session)
  const expired = useAuthStore((state) => state.expired)
  const signedOut = useAuthStore((state) => state.signedOut)
  return session ? <Outlet /> : <Navigate to={expired ? '/session-expired' : signedOut ? '/' : '/login'} replace />
}

export function SelectOrganization() {
  const { t } = useTranslation('auth')
  const session = useAuthStore((state) => state.session)
  const workspace = useAuthStore((state) => state.workspace)
  const select = useAuthStore((state) => state.select)
  const navigate = useNavigate()
  const submit = useSubmission()

  if (!session) return null
  if (session.platform) return <Navigate to="/admin" replace />
  if (workspace && session.workspaces.length === 1) return <Navigate to={destination(workspace.role)} replace />

  return (
    <>
      <AuthHeading title={t('workspaceTitle')} description={t(session.workspaces.length ? 'workspaceCopy' : 'emptyWorkspace')} />
      <div className="grid gap-3">
        {session.workspaces.map((option) => (
          <Card key={option.id} className="flex flex-wrap items-center justify-between gap-3 p-4">
            <div className="flex min-w-0 items-center gap-3"><Building2 className="shrink-0 text-primary" aria-hidden="true" /><div className="min-w-0"><p className="break-words font-bold">{option.name}</p><p className="text-sm text-muted-foreground">{t(`roles.${option.role}`)}</p></div></div>
            <Button disabled={submit.busy} onClick={() => { void submit.run(async (signal) => {
              try {
                const member = await getMembership(session.token, option.id, session.profile.id, sessionSignal(signal))
                if (signal.aborted) return
                select({ ...option, role: member.role })
                navigate(destination(member.role), { replace: true })
              } catch (error) {
                expireIfCurrent(error, session.token)
                throw error
              }
            }) }}>{t(submit.busy ? 'working' : 'continue')}</Button>
          </Card>
        ))}
        <AuthError error={submit.error} />
      </div>
      <div className="mt-5 flex flex-wrap gap-3"><Button variant="outline" asChild><Link to="/join">{t('joinTitle')}</Link></Button><SignOut /></div>
    </>
  )
}

function SignOut() {
  const { t } = useTranslation('auth')
  const clear = useAuthStore((state) => state.clear)
  return <Button onClick={() => clear(false, true)} variant="outline">{t('signOut')}</Button>
}

export function Workspace({ area }: { area: 'agent' | 'organization' | 'admin' }) {
  const { t } = useTranslation('auth')
  const session = useAuthStore((state) => state.session)
  const workspace = useAuthStore((state) => state.workspace)
  if (!session) return null
  if (area === 'admin' && !session.platform) return <Navigate to="/403" replace />
  if (area !== 'admin' && session.platform) return <Navigate to="/403" replace />
  if (area !== 'admin' && !workspace) return <Navigate to="/select-organization" replace />
  if (workspace && area !== 'admin' && destination(workspace.role) !== '/' + area) return <Navigate to="/403" replace />
  return <><AuthHeading title={t(`areas.${area}`)} description={t('preparing')} />
    {workspace && <p className="mb-4 break-words text-sm">{workspace.name} · {t(`roles.${workspace.role}`)}</p>}
    <div className="flex flex-wrap gap-2">{session.workspaces.length > 1 && <Button asChild><Link to="/select-organization">{t('switchWorkspace')}</Link></Button>}<SignOut /></div></>
}

export function AccessDenied() {
  const { t } = useTranslation('auth')
  const session = useAuthStore((state) => state.session)
  return <><ShieldAlert className="mb-3 text-primary" aria-hidden="true" /><AuthHeading title={t('deniedTitle')} description={t('deniedCopy')} /><Button asChild><Link to={session ? '/select-organization' : '/'}>{t(session ? 'workspaceTitle' : 'home')}</Link></Button></>
}

export function SessionExpired() {
  const { t } = useTranslation('auth')
  return <><AuthHeading title={t('expiredTitle')} description={t('expiredCopy')} /><Button asChild><Link to="/login">{t('signIn')}</Link></Button></>
}

export function InvitationSuccess() {
  const { t } = useTranslation('auth')
  const { state } = useLocation()
  if (!state?.completed) return <Navigate to="/accept-invitation" replace />
  return <><MailCheck className="mb-3 text-primary" aria-hidden="true" /><AuthHeading title={t('inviteSuccess')} description={t('inviteSuccessCopy')} /><Button asChild><Link to="/login">{t('signIn')}</Link></Button></>
}

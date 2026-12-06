import { useState } from 'react'
import { Navigate, Link, useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useForm, useWatch } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Button } from '@/components/ui/button'
import { expireIfCurrent, sessionSignal, useAuthStore } from '@/stores/authStore'
import { acceptInvitation, type InvitationAction } from '@/services/api/onboarding'
import { clearInvitation, invitationToken } from './invitationContext'
import { AuthError, AuthField, AuthHeading } from './AuthFields'
import { PasswordHint } from './JoinPage'
import { useSubmission } from './useSubmission'

const registration = z.object({ full_name: z.string().trim().min(2).max(150), password: z.string().min(8).max(128), confirm: z.string() }).refine(({ password, confirm }) => password === confirm, { path: ['confirm'] })
const reactivation = z.object({ password: z.string().min(1).max(128) })

export function InvitationPage({ action = 'accept' }: { action?: InvitationAction }) {
  const { t } = useTranslation('auth')
  const navigate = useNavigate()
  const session = useAuthStore((state) => state.session)
  const signOut = useAuthStore((state) => state.clear)
  const submit = useSubmission()
  const registerForm = useForm({ resolver: zodResolver(registration) })
  const reactivateForm = useForm({ resolver: zodResolver(reactivation) })
  const password = useWatch({ control: registerForm.control, name: 'password' })
  const [token] = useState(invitationToken)

  if (!token) {
    if (action !== 'accept') return <Navigate to="/accept-invitation" replace />
    return <><AuthHeading title={t('inviteTitle')} description={t('missingInvitation')} /><Button asChild><Link to="/login">{t('signIn')}</Link></Button></>
  }
  if (session && action !== 'accept') return <Navigate to="/accept-invitation" replace />

  function send(data: { full_name?: string; password?: string }) {
    if (!token) return
    return submit.run(async (signal) => {
      try {
        await acceptInvitation(action, token, data, session ? sessionSignal(signal) : signal, session?.token)
      } catch (error) {
        if (session) expireIfCurrent(error, session.token)
        throw error
      }
      if (!signal.aborted) {
        clearInvitation()
        registerForm.reset()
        reactivateForm.reset()
        signOut()
        navigate('/invitation/success', { replace: true, state: { completed: true } })
      }
    })
  }
  return (
    <>
      <AuthHeading title={t(action === 'accept' ? 'inviteTitle' : action === 'register' ? 'registerTitle' : 'reactivateTitle')}
        description={t(action === 'accept' ? 'inviteCopy' : action === 'register' ? 'registerCopy' : 'reactivateCopy')} />
      {action === 'accept' && (
        <div className="space-y-3">
          {session ? (
            <><p className="break-words text-sm">{t('signedInAs', { email: session.profile.email })}</p>
              <Button variant="gradient" disabled={submit.busy} onClick={() => { void send({}) }}>{t(submit.busy ? 'working' : 'accept')}</Button>
              <Button variant="outline" className="ms-2" disabled={submit.busy} onClick={() => { signOut(); navigate('/login') }}>{t('switchAccount')}</Button></>
          ) : (
            <div className="grid gap-2">
              <Button asChild variant="gradient"><Link to="/login">{t('existingAccount')}</Link></Button>
              <Button asChild variant="outline"><Link to="/invitation/register">{t('registerTitle')}</Link></Button>
              <Button asChild variant="outline"><Link to="/invitation/reactivate">{t('reactivateTitle')}</Link></Button>
            </div>
          )}
          <AuthError error={submit.error} mode="invitation" />
        </div>
      )}
      {action === 'register' && (
        <form className="space-y-4" noValidate onSubmit={registerForm.handleSubmit(({ full_name, password }) => send({ full_name, password }))}>
          <AuthField registration={registerForm.register('full_name')} id="invite-name" label={t('fields.full_name')} autoComplete="name" invalid={!!registerForm.formState.errors.full_name} />
          <AuthField registration={registerForm.register('password')} id="invite-password" type="password" label={t('password')} autoComplete="new-password" invalid={!!registerForm.formState.errors.password} />
          <AuthField registration={registerForm.register('confirm')} id="invite-confirm" type="password" label={t('fields.confirm')} autoComplete="new-password" invalid={!!registerForm.formState.errors.confirm} />
          <PasswordHint value={password} /><AuthError error={submit.error} mode="invitation" />
          <Button disabled={submit.busy} type="submit" variant="gradient">{t(submit.busy ? 'working' : 'registerTitle')}</Button>
        </form>
      )}
      {action === 'reactivate' && (
        <form className="space-y-4" noValidate onSubmit={reactivateForm.handleSubmit((data) => send(data))}>
          <AuthField registration={reactivateForm.register('password')} id="reactivate-password" type="password" label={t('password')} autoComplete="current-password" invalid={!!reactivateForm.formState.errors.password} />
          <AuthError error={submit.error} mode="invitation" />
          <Button disabled={submit.busy} type="submit" variant="gradient">{t(submit.busy ? 'working' : 'reactivateTitle')}</Button>
        </form>
      )}
      <div className="mt-4 flex flex-wrap gap-4 text-sm">
        {action !== 'accept' && <Link to="/accept-invitation" className="text-primary underline">{t('previous')}</Link>}
        <Link to="/" onClick={clearInvitation} className="text-primary underline">{t('abandon')}</Link>
      </div>
    </>
  )
}

export function RegisterPage() { return <InvitationPage action="register" /> }
export function ReactivatePage() { return <InvitationPage action="reactivate" /> }

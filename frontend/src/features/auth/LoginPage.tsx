import { zodResolver } from '@hookform/resolvers/zod'
import { ArrowRight } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { z } from 'zod'
import { Button } from '@/components/ui/button'
import { authenticate } from '@/services/api/auth'
import { useAuthStore } from '@/stores/authStore'
import { AuthError, AuthField, AuthHeading } from './AuthFields'
import { invitationToken } from './invitationContext'
import { useSubmission } from './useSubmission'

const schema = z.object({ email: z.email(), password: z.string().min(1) })

export function LoginPage() {
  const { t } = useTranslation('auth')
  const navigate = useNavigate()
  const session = useAuthStore((state) => state.session)
  const start = useAuthStore((state) => state.start)
  const { register, handleSubmit, reset, formState: { errors } } = useForm({ resolver: zodResolver(schema) })
  const submit = useSubmission()
  if (session) return <Navigate to={invitationToken() ? '/accept-invitation' : '/select-organization'} replace />

  return (
    <div className="auth-login mx-auto w-full max-w-md">
      <AuthHeading title={t('loginTitle')} description={t('loginCopy')} />
      <form noValidate className="space-y-4" onSubmit={handleSubmit(({ email, password }) => submit.run(async (signal) => {
        const result = await authenticate(email, password, signal)
        if (signal.aborted) return
        start(result)
        reset()
        navigate(invitationToken() ? '/accept-invitation' : '/select-organization', { replace: true })
      }))}>
        <AuthField registration={register('email')} id="login-email" label={t('email')} type="email" autoComplete="username" invalid={!!errors.email} />
        <AuthField registration={register('password')} id="login-password" label={t('password')} type="password" autoComplete="current-password" invalid={!!errors.password} />
        <AuthError error={submit.error} mode="login" />
        <Button type="submit" disabled={submit.busy} aria-busy={submit.busy} variant="gradient" className="w-full">
          {t(submit.busy ? 'working' : 'signIn')}<ArrowRight aria-hidden="true" />
        </Button>
      </form>
      <p className="mt-5 text-sm text-muted-foreground">{t('newOrganizationQuestion')}{' '}
        <Link className="focus-ring rounded-sm font-semibold text-primary underline underline-offset-4" to="/join">{t('joinTitle')}</Link>
      </p>
    </div>
  )
}

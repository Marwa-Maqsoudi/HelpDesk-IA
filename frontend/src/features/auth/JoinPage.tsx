import { useRef, useState } from 'react'
import { ArrowLeft, ArrowRight, Building2, Check, Info, MailCheck, UserRound } from 'lucide-react'
import { z } from 'zod'
import { zodResolver } from '@hookform/resolvers/zod'
import { useForm, useWatch } from 'react-hook-form'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { Button } from '@/components/ui/button'
import { requestOrganization } from '@/services/api/onboarding'
import { expireIfCurrent, sessionSignal, useAuthStore } from '@/stores/authStore'
import { AuthError, AuthField, AuthHeading } from './AuthFields'
import { useSubmission } from './useSubmission'

const organization = z.object({
  name: z.string().trim().min(2).max(150), email: z.email(), organization_type: z.string().trim().min(2).max(100),
  description: z.string().trim().min(10).max(2000),
})
const visitor = organization.extend({ full_name: z.string().trim().min(2).max(150), personal_email: z.email().max(255), password: z.string().min(8).max(128), confirm: z.string() })
  .refine((values) => values.password === values.confirm, { path: ['confirm'], when: ({ value }) => z.object({ password: z.string(), confirm: z.string() }).safeParse(value).success })
type Values = z.input<typeof visitor>
const steps = ['personal', 'organization', 'review'] as const
const personal = ['full_name', 'personal_email', 'password', 'confirm'] as const
const organizationFields = ['name', 'email', 'organization_type', 'description'] as const
const reviewGroups = [
  { step: 0, fields: ['full_name', 'personal_email'], Icon: UserRound },
  { step: 1, fields: organizationFields, Icon: Building2 },
] as const
let submitted = false

export function JoinPage() {
  const { t } = useTranslation('auth')
  const session = useAuthStore((state) => state.session)
  const navigate = useNavigate()
  const [step, setStep] = useState(0)
  const marker = useRef<HTMLHeadingElement>(null)
  const { control, register, trigger, handleSubmit, getValues, reset, formState: { errors } } = useForm<Values>({
    resolver: zodResolver(visitor),
    defaultValues: session ? { full_name: session.profile.full_name, personal_email: session.profile.email } : undefined,
  })
  const passwordValue = useWatch({ control, name: 'password' })
  const descriptionValue = useWatch({ control, name: 'description' })
  const signedInForm = useForm({ resolver: zodResolver(organization) })
  const submit = useSubmission()
  function move(next: number) {
    setStep(next)
    requestAnimationFrame(() => marker.current?.focus())
  }
  function send(fields: z.infer<typeof organization>, applicant?: { full_name: string; personal_email: string; password: string }) {
    return submit.run(async (signal) => {
      try {
        await requestOrganization(fields, session ? sessionSignal(signal) : signal, applicant, session?.token)
      } catch (error) {
        if (session) expireIfCurrent(error, session.token)
        throw error
      }
      if (!signal.aborted) {
        submitted = true
        reset()
        signedInForm.reset()
        navigate('/join/success', { replace: true })
      }
    })
  }
  return (
    <>
      <AuthHeading title={t('joinTitle')} description={t('joinCopy')} />
      {session ? (
        <form className="space-y-4" noValidate onSubmit={signedInForm.handleSubmit((data) => send(data))}>
          {organizationFields.map((key) => <AuthField key={key} registration={signedInForm.register(key)} id={key} label={t(`fields.${key}`)} type={key === 'email' ? 'email' : 'text'} multiline={key === 'description'} invalid={!!signedInForm.formState.errors[key]} />)}
          <AuthError error={submit.error} mode="join" /><Button type="submit" disabled={submit.busy} variant="gradient">{t(submit.busy ? 'working' : 'submitRequest')}</Button>
        </form>
      ) : (
        <div>
          <ol className="auth-stepper mb-3 text-xs font-semibold text-muted-foreground">
            {steps.map((key, index) => (
              <li key={key} className={index === step ? 'auth-step text-primary' : 'auth-step'} data-complete={index < step} aria-current={index === step ? 'step' : undefined}>
                <span className="auth-step-marker" aria-hidden="true">{index < step ? <Check className="size-4" /> : index + 1}</span>
                <span>{t(`steps.${key}`)}{index < step && <span className="sr-only"> · {t('stepComplete')}</span>}</span>
              </li>
            ))}
          </ol>
          <h2 className="mb-2 font-bold" tabIndex={-1} ref={marker}>{t(`steps.${steps[step]}`)}</h2>
          {step === 1 && <p className="mb-3 text-sm text-muted-foreground">{t('organizationDetailsCopy')}</p>}
          <form noValidate className="auth-join-form space-y-3" onSubmit={(event) => {
            if (step < 2) {
              event.preventDefault()
              void trigger(step === 0 ? [...personal] : [...organizationFields], { shouldFocus: true }).then((valid) => { if (valid) move(step + 1) })
            } else {
              void handleSubmit(({ full_name, personal_email, password, name, email, organization_type, description }) =>
                send({ name, email, organization_type, description }, { full_name, personal_email, password }))(event)
            }
          }}>
            <div className="auth-step-body space-y-2.5" key={step}>
            {step < 2 && (step === 0 ? personal : organizationFields).map((key) => (
              <AuthField key={key} registration={register(key)} id={key} label={t(`fields.${key}`)} invalid={!!errors[key]} multiline={key === 'description'}
                type={key === 'password' || key === 'confirm' ? 'password' : key.endsWith('email') ? 'email' : 'text'}
                autoComplete={key === 'password' || key === 'confirm' ? 'new-password' : key === 'full_name' ? 'name' : undefined} />
            ))}
            {step === 0 && <PasswordHint value={passwordValue} />}
            {step === 1 && <p className="text-end text-xs text-muted-foreground">{t('descriptionCount', { count: descriptionValue?.length ?? 0 })}</p>}
            {step === 2 && <>
              <div className="grid gap-3 sm:grid-cols-2">
                {reviewGroups.map(({ step: target, fields, Icon }) => (
                  <section key={target} className="min-w-0 rounded-lg border border-border bg-card p-3 text-sm">
                    <header className="mb-2 flex items-center justify-between gap-2">
                      <h3 className="flex items-center gap-1.5 font-bold"><Icon className="size-4 shrink-0 text-primary" aria-hidden="true" />{t(`steps.${steps[target]}`)}</h3>
                      <Button variant="ghost" className="min-h-8 px-2 text-primary" onClick={() => move(target)}>{t('edit')}</Button>
                    </header>
                    <dl className="space-y-2">{fields.map((key) => <div key={key}><dt className="font-semibold">{t(`fields.${key}`)}</dt><dd className="whitespace-pre-wrap text-muted-foreground [overflow-wrap:anywhere]">{getValues(key)}</dd></div>)}</dl>
                  </section>
                ))}
              </div>
              <p className="flex gap-2 text-sm text-muted-foreground"><Info aria-hidden="true" className="size-4 shrink-0 text-primary" />{t('joinCopy')}</p>
            </>}
            </div>
            <AuthError error={submit.error} mode="join" />
            <div className="flex flex-wrap items-center gap-2">
              {step > 0 && <Button variant="outline" disabled={submit.busy} onClick={() => move(step - 1)}><ArrowLeft aria-hidden="true" />{t('previous')}</Button>}
              <Button type="submit" disabled={submit.busy} aria-busy={submit.busy} variant="gradient" className="ms-auto">{t(submit.busy ? 'working' : step === 2 ? 'submitRequest' : 'continue')}<ArrowRight aria-hidden="true" /></Button>
            </div>
          </form>
        </div>
      )}
    </>
  )
}

export function PasswordHint({ value }: { value?: string }) {
  const { t } = useTranslation('auth')
  const compliant = value !== undefined && value.length >= 8 && value.length <= 128
  return <p className="text-xs text-muted-foreground" aria-live="polite">{t(compliant ? 'passwordOk' : 'passwordRule')}</p>
}

export function JoinSuccessPage() {
  const { t } = useTranslation('auth')
  if (!submitted) return <Navigate to="/join" replace />
  return <><MailCheck aria-hidden="true" className="mb-3 size-10 text-primary" /><AuthHeading title={t('submittedTitle')} description={t('submittedCopy')} /><p className="mb-5 text-sm text-muted-foreground">{t('submittedNext')}</p><div className="flex flex-wrap gap-3"><Button asChild variant="outline"><Link to="/">{t('home')}</Link></Button><Button asChild><Link to="/login">{t('signIn')}</Link></Button></div></>
}

import { useState } from 'react'
import { useForm, useWatch } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { ArrowLeft, Check, Info, Link2, Mail, Send, ShieldCheck, Ticket } from 'lucide-react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useQuery } from '@tanstack/react-query'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { useSubmission } from '@/features/auth/useSubmission'
import { resolveLanguage } from '@/locales/i18n'
import { depositSupportTicket, getSupportOrganization, recoverSupportLink, type PublicOrganization } from '@/services/api/support'
import type { ApiError } from '@/services/api/errors'
import { OrganizationMark } from './DirectoryPage'
import { SupportHero } from './SupportLayout'
import { organizationPath } from './supportLinks'

const email = z.string().trim().pipe(z.email().max(255))
const deposit = z.object({ email, name: z.string().trim().max(150), subject: z.string().trim().min(1).max(255), description: z.string().trim().min(1).max(8000) })
const recovery = z.object({ email, reference: z.string().trim().regex(/^[a-f0-9]{32}$/i) })
const steps = [{ key: 'submit', Icon: Send }, { key: 'confirm', Icon: Mail }, { key: 'process', Icon: Ticket }, { key: 'response', Icon: Check }] as const
let submitted: Pick<PublicOrganization, 'name' | 'slug'> | null = null

export function SupportError({ error }: { error: ApiError | null }) {
  const { t } = useTranslation('support')
  if (!error) return null
  const key = error.status === 429 ? 'rate' : error.status === 409 ? 'admission' : error.status === 410 ? 'invalid'
    : error.status === 401 ? 'expired' : error.status === 404 ? 'organization' : [413, 422].includes(error.status ?? 0) ? 'validation' : 'unavailable'
  return <p role="alert" tabIndex={-1} ref={(node) => node?.focus()} className="rounded-lg border border-danger/30 bg-danger-soft p-3 text-sm text-danger">{t(`errors.${key}`)}</p>
}

export function OrganizationPortal() {
  const { slug = '' } = useParams()
  const { t } = useTranslation('support')
  const query = useQuery({ queryKey: ['support', 'organization', slug], queryFn: ({ signal }) => getSupportOrganization(slug, signal) })
  return <div className="support-width py-6 sm:py-8">
    <Link to="/support" className="focus-ring mb-5 inline-flex items-center gap-2 rounded text-sm font-semibold text-primary"><ArrowLeft className="size-4" aria-hidden="true" />{t('directory.all')}</Link>
    {query.isPending ? <p role="status">{t('loading')}</p> : query.isError ? <>
      <SupportError error={query.error as ApiError} />
      {(query.error as ApiError).status !== 404 && <Button variant="outline" className="mt-3" onClick={() => void query.refetch()}>{t('retry')}</Button>}
    </> : <>
      <div className="mb-6 flex items-start gap-3"><OrganizationMark key={query.data.slug} organization={query.data} />
        <div className="min-w-0"><h1 className="break-words text-3xl font-extrabold leading-tight">{query.data.name}</h1><p className="mt-1 text-sm font-semibold text-primary">{t('center')}</p>
          {query.data.public_description && <p className="mt-2 whitespace-pre-wrap break-words text-muted-foreground">{query.data.public_description}</p>}</div>
      </div>
      <div className="grid gap-4 lg:grid-cols-[minmax(0,1.65fr)_minmax(0,1fr)]">
        <DepositForm key={query.data.slug} org={query.data} />
        <aside className="space-y-4"><section className="support-panel"><h2 className="mb-4 text-xl font-bold">{t('deposit.how')}</h2>
          <ol className="space-y-4">{steps.map(({ key, Icon }) => <li key={key} className="flex gap-3"><span className="support-feature-icon"><Icon aria-hidden="true" className="size-5" /></span>
            <div><p className="font-semibold">{t(`steps.${key}.title`)}</p><p className="text-sm text-muted-foreground">{t(`steps.${key}.copy`)}</p></div></li>)}</ol>
        </section><section className="support-panel flex gap-3"><ShieldCheck aria-hidden="true" className="shrink-0 text-primary" /><div><h2 className="font-bold">{t('deposit.noAccount')}</h2><p className="text-sm text-muted-foreground">{t('deposit.noAccountCopy')}</p></div></section></aside>
      </div>
    </>}
  </div>
}

function DepositForm({ org }: { org: PublicOrganization }) {
  const { t, i18n } = useTranslation('support')
  const navigate = useNavigate()
  const submit = useSubmission()
  const { register, control, handleSubmit, reset, formState: { errors } } = useForm({ resolver: zodResolver(deposit), defaultValues: { name: '' } })
  const description = useWatch({ control, name: 'description' })
  return <section className="support-panel">
    <h2 className="flex items-center gap-2 text-xl font-bold"><Ticket aria-hidden="true" className="text-primary" />{t('deposit.title')}</h2>
    <p className="mb-4 mt-1 text-sm text-muted-foreground">{t('deposit.copy')}</p>
    <form noValidate className="space-y-4" onSubmit={handleSubmit((values) => submit.run(async (signal) => {
      const { name, ...fields } = values
      await depositSupportTicket(org.slug, { ...fields, ...(name ? { name } : {}), locale: resolveLanguage(i18n.resolvedLanguage) }, signal)
      if (signal.aborted) return
      submitted = { name: org.name, slug: org.slug }
      reset()
      navigate('/support/submitted', { replace: true })
    }))}>
      {(['email', 'name', 'subject', 'description'] as const).map((key) => <div key={key} className="space-y-1.5">
        <Label htmlFor={key}>{t(`fields.${key}`)}</Label>
        {key === 'description'
          ? <Textarea {...register(key)} id={key} rows={5} maxLength={8000} aria-required aria-invalid={!!errors[key]} aria-describedby={errors[key] ? key + '-error' : 'description-length'} placeholder={t('fields.describe')} />
          : <Input {...register(key)} id={key} type={key === 'email' ? 'email' : 'text'} maxLength={key === 'name' ? 150 : 255}
            autoComplete={key === 'name' || key === 'email' ? key : undefined} aria-required={key !== 'name'} aria-invalid={!!errors[key]} aria-describedby={errors[key] ? key + '-error' : undefined} />}
        {key === 'description' && <p id="description-length" className="text-end text-xs text-muted-foreground">{t('fields.length', { count: description?.length ?? 0 })}</p>}
        {errors[key] && <p id={key + '-error'} className="text-sm text-danger">{t('errors.validation')}</p>}
      </div>)}
      <p className="flex gap-2 text-sm text-muted-foreground"><Info className="size-4 shrink-0 text-primary" aria-hidden="true" />{t('deposit.emailFirst')}</p>
      <SupportError error={submit.error} />
      <Button type="submit" variant="gradient" disabled={submit.busy} aria-busy={submit.busy} className="w-full"><Send aria-hidden="true" />{t(submit.busy ? 'loading' : 'deposit.send')}</Button>
    </form>
  </section>
}

export function SubmittedPage() {
  const { t } = useTranslation('support')
  return <><SupportHero title={t(submitted ? 'submitted.title' : 'submitted.neutralTitle')} description={t(submitted ? 'submitted.copy' : 'submitted.neutral')} />
    <div className="support-width py-6">{submitted && <section className="support-panel mb-4"><h2 className="break-words text-xl font-bold">{submitted.name}</h2>
      <ul className="mt-4 grid gap-4 sm:grid-cols-3">{([{ key: 'inbox', Icon: Mail }, { key: 'confirm', Icon: Link2 }, { key: 'track', Icon: Ticket }] as const).map(({ key, Icon }) =>
        <li key={key}><Icon className="mb-1 text-primary" aria-hidden="true" /><p className="font-semibold">{t(`submitted.${key}`)}</p></li>)}</ul>
    </section>}
    <div className="flex flex-wrap gap-3">{submitted && <Button asChild variant="outline"><Link to={organizationPath(submitted.slug)}>{t('submitted.back')}</Link></Button>}<Button asChild><Link to="/support">{t('directory.all')}</Link></Button></div></div>
  </>
}

export function RecoveryPage() {
  const { t } = useTranslation('support')
  const [sent, setSent] = useState(false)
  const submit = useSubmission()
  const { register, handleSubmit, reset, formState: { errors } } = useForm({ resolver: zodResolver(recovery) })
  return <><SupportHero title={t('nav.recover')} description={t('recovery.copy')} /><div className="support-width py-6">
    <div className="support-panel max-w-xl">
      {sent ? <p role="status">{t('recovery.ack')}</p> : <form noValidate className="space-y-4" onSubmit={handleSubmit(({ email, reference }) => submit.run(async (signal) => {
        await recoverSupportLink(email, reference, signal)
        if (!signal.aborted) { reset(); setSent(true) }
      }))}>
        {(['email', 'reference'] as const).map((key) => <div key={key} className="space-y-1.5"><Label htmlFor={key}>{t(`fields.${key}`)}</Label>
          <Input {...register(key)} id={key} type={key === 'email' ? 'email' : 'text'} maxLength={key === 'email' ? 255 : 32} autoComplete={key === 'email' ? 'email' : 'off'}
            aria-required aria-invalid={!!errors[key]} aria-describedby={errors[key] ? key + '-error' : undefined} />
          {errors[key] && <p id={key + '-error'} className="text-sm text-danger">{t('errors.validation')}</p>}</div>)}
        <SupportError error={submit.error} /><Button type="submit" variant="gradient" disabled={submit.busy}>{t(submit.busy ? 'loading' : 'recovery.send')}</Button>
      </form>}
    </div>
  </div></>
}

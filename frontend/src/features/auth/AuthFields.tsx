import { useState } from 'react'
import type { UseFormRegisterReturn } from 'react-hook-form'
import { BriefcaseBusiness, Building2, Eye, EyeOff, LockKeyhole, Mail, UserRound } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Label } from '@/components/ui/label'
import { Button } from '@/components/ui/button'
import type { ApiError } from '@/services/api/errors'

export function AuthHeading({ title, description }: { title: string; description: string }) {
  return <header className="auth-heading mb-4"><h1 tabIndex={-1} className="text-3xl font-extrabold tracking-tight sm:text-4xl">{title}</h1><p className="mt-2 text-sm leading-relaxed text-muted-foreground">{description}</p></header>
}

type FieldProps = { id: string; label: string; invalid?: boolean; multiline?: boolean; type?: string; autoComplete?: string; registration: UseFormRegisterReturn }

export function AuthField({ id, label, invalid, multiline, type, autoComplete, registration }: FieldProps) {
  const { t } = useTranslation('auth')
  const [visible, setVisible] = useState(false)
  const name = registration.name
  const isPassword = type === 'password'
  const Icon = isPassword ? LockKeyhole : name.endsWith('email') ? Mail : name === 'name' ? Building2
    : name === 'organization_type' ? BriefcaseBusiness : name === 'full_name' ? UserRound : null
  const placeholder = isPassword
    ? t(name === 'confirm' ? 'placeholders.confirm' : autoComplete === 'new-password' ? 'placeholders.newPassword' : 'placeholders.password')
    : t(name === 'full_name' ? 'placeholders.full_name' : name === 'name' ? 'placeholders.name'
      : name === 'organization_type' ? 'placeholders.organization_type' : name === 'description' ? 'placeholders.description'
        : id === 'email' ? 'placeholders.organizationEmail' : 'placeholders.email')
  const shared = { id, 'aria-invalid': invalid || undefined, 'aria-describedby': invalid ? id + '-error' : undefined }
  return (
    <div className="space-y-1.5">
      <Label htmlFor={id}>{label}</Label>
      {multiline ? (
        <Textarea {...shared} {...registration} placeholder={placeholder} maxLength={2000} rows={4} />
      ) : (
        <div className="relative">
          {Icon && <Icon className="pointer-events-none absolute start-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden="true" />}
          <Input {...registration} {...shared} placeholder={placeholder} autoComplete={autoComplete}
            className={`${Icon ? 'ps-9' : ''} ${isPassword ? 'pe-12' : ''}`} type={isPassword && visible ? 'text' : type} />
          {isPassword && <Button variant="ghost" className="absolute end-1 top-1/2 size-9 min-h-0 -translate-y-1/2 p-0"
            onClick={() => setVisible(!visible)} aria-controls={id} aria-label={t(visible ? 'hidePassword' : 'showPassword')} aria-pressed={visible}>
            {visible ? <EyeOff aria-hidden="true" /> : <Eye aria-hidden="true" />}
          </Button>}
        </div>
      )}
      {invalid && <p id={id + '-error'} className="text-sm text-danger">{t(id.includes('confirm') ? 'matchPassword' : 'checkField')}</p>}
    </div>
  )
}

export function AuthError({ error, mode }: { error: ApiError | null; mode?: 'login' | 'invitation' | 'join' }) {
  const { t } = useTranslation('auth')
  if (!error) return null
  const key = error.status === 429 ? 'rateLimit'
    : error.kind === 'network' || error.kind === 'timeout' || error.kind === 'server' ? 'unavailable'
    : mode === 'login' && error.status === 401 ? 'invalidLogin'
    : mode === 'invitation' && error.status === 410 ? 'expiredInvitation'
    : mode === 'invitation' ? 'invalidInvitation'
    : mode === 'join' ? 'requestError' : 'genericError'
  return <p role="alert" ref={(node) => node?.focus()} tabIndex={-1} className="rounded-lg border border-danger/25 bg-danger-soft p-3 text-sm text-danger">{t(key)}</p>
}

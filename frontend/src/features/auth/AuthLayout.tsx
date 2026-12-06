import { Link, Outlet } from 'react-router-dom'
import { ArrowLeft, ShieldCheck, Sparkles, Users } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Logo } from '@/components/common/Logo'
import { ThemeSelector } from '@/components/common/ThemeSelector'
import { LanguageSelector } from '@/components/common/LanguageSelector'
import { HeroStaticFallback } from '@/features/landing/components/HeroStaticFallback'
import './auth.css'

const panels = [
  { key: 'secure', Icon: ShieldCheck },
  { key: 'assistance', Icon: Sparkles },
  { key: 'team', Icon: Users },
] as const

export function AuthLayout() {
  const { t } = useTranslation('auth')
  return (
    <div className="auth-layout">
      <aside className="auth-brand">
        <Logo className="w-44" />
        <div className="auth-scene">
          <div className="auth-robot"><HeroStaticFallback /></div>
          <ul aria-hidden="true">
            {panels.map(({ key, Icon }) => (
              <li key={key} className={`auth-float auth-float-${key}`}>
                <Icon className="size-4 shrink-0" />
                <div><p className="font-semibold">{t(`panels.${key}.title`)}</p><p className="text-muted-foreground">{t(`panels.${key}.copy`)}</p></div>
              </li>
            ))}
          </ul>
        </div>
        <div><p className="font-heading text-3xl font-bold">{t('brandTitle')}</p><p className="mt-3 text-sm text-muted-foreground">{t('brandCopy')}</p></div>
      </aside>
      <div className="flex min-w-0 flex-col">
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-border px-4 py-3 sm:px-8">
          <Link to="/" className="focus-ring flex min-h-10 items-center gap-2 rounded text-sm"><ArrowLeft className="size-4" aria-hidden="true" />{t('home')}</Link>
          <div className="flex gap-2"><ThemeSelector compact /><LanguageSelector compact /></div>
        </header>
        <main id="content" className="auth-main mx-auto w-full max-w-2xl flex-1 px-5 py-6 sm:px-9">
          <Logo className="mb-6 w-36 lg:hidden" />
          <Outlet />
        </main>
        <footer className="px-5 pb-5 text-center text-xs text-muted-foreground">{t('copyright', { year: new Date().getFullYear() })}</footer>
      </div>
    </div>
  )
}

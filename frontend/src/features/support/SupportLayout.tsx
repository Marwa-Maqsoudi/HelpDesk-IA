import { Headphones, House, Link2, Ticket } from 'lucide-react'
import { Link, NavLink, Outlet } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { Logo } from '@/components/common/Logo'
import { ThemeSelector } from '@/components/common/ThemeSelector'
import { LanguageSelector } from '@/components/common/LanguageSelector'
import { HeroStaticFallback } from '@/features/landing/components/HeroStaticFallback'
import './support.css'

const links = [
  { path: '/', key: 'home', Icon: House },
  { path: '/support', key: 'directory', Icon: Headphones },
  { path: '/support/track', key: 'track', Icon: Ticket },
  { path: '/support/recover', key: 'recover', Icon: Link2 },
] as const

export function SupportLayout() {
  const { t } = useTranslation('support')
  return (
    <div className="support-shell">
      <a href="#support-content" className="focus-ring sr-only focus:not-sr-only">{t('skip')}</a>
      <header className="border-b border-border bg-card">
        <div className="support-header support-width">
          <Link to="/" className="focus-ring rounded"><Logo className="w-36 sm:w-44" /></Link>
          <nav aria-label={t('navigation')} className="support-nav">
            {links.map(({ path, key, Icon }) => <NavLink key={path} to={path} end className="support-nav-link focus-ring"><Icon className="size-4" aria-hidden="true" />{t(`nav.${key}`)}</NavLink>)}
          </nav>
          <div className="flex gap-2"><ThemeSelector compact /><LanguageSelector compact /></div>
        </div>
      </header>
      <main id="support-content" tabIndex={-1} className="flex-1"><Outlet /></main>
      <footer className="border-t border-border bg-card">
        <div className="support-width flex flex-wrap items-center justify-between gap-3 py-4 text-sm text-muted-foreground">
          <div className="flex flex-wrap items-center gap-3"><Logo className="w-32" /><span>{t('center')}</span></div>
          <p>{t('copyright', { year: new Date().getFullYear() })}</p>
        </div>
      </footer>
    </div>
  )
}

export function SupportHero({ title, description }: { title: string; description: string }) {
  const { t } = useTranslation('support')
  return <section className="support-hero"><div className="support-width grid items-center gap-4 py-6 sm:grid-cols-[1fr_auto] sm:py-8">
    <div><p className="inline-flex items-center gap-2 rounded-full border border-border bg-secondary px-3 py-1 text-xs font-semibold text-primary"><Headphones aria-hidden="true" className="size-4" />{t('center')}</p>
      <h1 className="mt-3 text-[clamp(1.8rem,5vw,3rem)] font-extrabold leading-tight tracking-tight">{title}</h1>
      <p className="mt-2 max-w-xl text-sm text-muted-foreground sm:text-base">{description}</p>
    </div><div className="support-illustration hidden sm:block"><HeroStaticFallback /></div>
  </div></section>
}

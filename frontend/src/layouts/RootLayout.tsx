import type { ComponentType } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, NavLink, Outlet, useMatches } from 'react-router-dom'
import { LanguageSelector } from '@/components/common/LanguageSelector'
import { Logo } from '@/components/common/Logo'
import { ThemeSelector } from '@/components/common/ThemeSelector'
import { ThemeToggle } from '@/components/common/ThemeToggle'

const linkClass = 'focus-ring interactive rounded-sm text-sm text-muted-foreground hover:text-foreground aria-[current=page]:font-semibold aria-[current=page]:text-foreground'

export function RootLayout() {
  const { t } = useTranslation('common')
  const route = useMatches().at(-1)
  const { Header, Footer } = (route?.handle as { Header?: ComponentType; Footer?: ComponentType } | undefined) ?? {}

  const content = (
    <>
      <a href="#content" className="focus-ring sr-only focus:not-sr-only focus:fixed focus:top-4 focus:left-4 focus:z-50 focus:rounded-md focus:bg-card focus:p-3">{t('skip')}</a>
      {Header ? <Header /> : <header className="theme-surface border-b border-border bg-background text-foreground">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-5 py-4 sm:px-8">
          <Link to="/" className="focus-ring rounded-md"><Logo className="w-40" /></Link>
          <nav aria-label={t('navigation.main')} className="flex flex-wrap items-center gap-4">
            <NavLink to="/" end className={linkClass}>{t('navigation.home')}</NavLink>
            <NavLink to="/design-system" className={linkClass}>{t('navigation.designSystem')}</NavLink>
          </nav>
          <div className="flex flex-wrap items-center gap-2">
            <LanguageSelector />
            <ThemeSelector />
            <ThemeToggle />
          </div>
        </div>
      </header>}
      <main id="content" tabIndex={-1} className={Header ? 'landing-content' : undefined}><Outlet /></main>
      {Footer && <Footer />}
    </>
  )
  return Header ? <div className="landing-shell">{content}</div> : content
}

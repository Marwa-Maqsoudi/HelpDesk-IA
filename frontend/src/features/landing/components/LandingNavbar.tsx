import { useEffect, useId, useRef, useState } from 'react'
import { useLandingScrollspy } from '../hooks/useLandingScrollspy'
import { Menu } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { LanguageSelector } from '@/components/common/LanguageSelector'
import { Logo } from '@/components/common/Logo'
import { ThemeSelector } from '@/components/common/ThemeSelector'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from '@/components/ui/dialog'

const desktopQuery = '(min-width: 80rem)'
const availableSections = ['features', 'workflow', 'why-us', 'security', 'pricing', 'faq'] as const
const actions = [
  { label: 'navbar.support', target: '/support' },
] as const

export function LandingNavbar() {
  const { t } = useTranslation('landing')
  const [desktop, setDesktop] = useState(() => window.matchMedia(desktopQuery).matches)
  const [open, setOpen] = useState(false)
  const navbar = useRef<HTMLElement>(null)
  const active = useLandingScrollspy(navbar, availableSections)
  const logo = useRef<HTMLAnchorElement>(null)
  const menuTitle = useRef<HTMLHeadingElement>(null)
  const pendingAnchor = useRef<(typeof availableSections)[number] | 'home' | null>(null)
  const availability = useId()

  useEffect(() => {
    const media = window.matchMedia(desktopQuery)
    function syncLayout() {
      setDesktop(media.matches)
      if (media.matches) setOpen(false)
    }
    syncLayout()
    media.addEventListener('change', syncLayout)
    return () => media.removeEventListener('change', syncLayout)
  }, [])

  function closeMenu() {
    setOpen(false)
  }

  function goHome() {
    if (open) {
      pendingAnchor.current = 'home'
      closeMenu()
    } else {
      window.scrollTo({ top: 0, behavior: 'instant' })
    }
  }

  const navigation = (
    <nav aria-label={t('navbar.navigation')} className="flex flex-col gap-1.5 xl:flex-row xl:items-center xl:gap-1">
      <Link to="/" onClick={goHome} aria-current={!active ? 'page' : undefined} className="landing-nav-link focus-ring">
        {t('navbar.home')}
      </Link>
      {availableSections.map((section) => (
        <a key={section} href={`#${section}`} aria-current={active === section ? 'location' : undefined} onClick={() => {
          pendingAnchor.current = open ? section : null
          closeMenu()
        }} className="landing-nav-link focus-ring">
          {t(`navbar.${section}`)}
        </a>
      ))}
    </nav>
  )

  const preferences = (
    <div className="flex flex-wrap items-center gap-2">
      <ThemeSelector compact />
      <LanguageSelector compact />
    </div>
  )

  const accountActions = (
    <div className="flex flex-wrap items-center gap-3 xl:flex-nowrap">
      {actions.map(({ label, target }) => (
        <span key={target} role="link" aria-disabled="true" aria-describedby={availability} title={t('navbar.comingSoon')} className="text-sm font-medium whitespace-nowrap text-muted-foreground">
          {t(label)}
        </span>
      ))}
      <Link to="/login" onClick={closeMenu} className="focus-ring text-sm font-medium whitespace-nowrap text-muted-foreground hover:text-primary">{t('navbar.signIn')}</Link>
      <Button asChild variant="gradient" className="min-h-9 shrink-0 rounded-full whitespace-nowrap">
        <Link to="/join" onClick={closeMenu}>{t('hero.join')}</Link>
      </Button>
    </div>
  )

  return (
    <header ref={navbar} className="landing-navbar sticky top-0 z-40">
      <div className="landing-nav-inner">
        <Link ref={logo} to="/" onClick={goHome} className="focus-ring flex min-h-11 shrink-0 items-center rounded-md">
          <Logo className="w-[8.5rem]" />
        </Link>
        <p id={availability} className="sr-only">{t('navbar.comingSoon')}</p>
        <Dialog open={open} onOpenChange={setOpen}>
          {desktop ? (
            <>
              {navigation}
              <div className="flex items-center gap-3">{preferences}{accountActions}</div>
            </>
          ) : (
            <div className="flex items-center gap-1">
              {preferences}
            <DialogTrigger asChild>
              <Button variant="outline" className="size-11 border-border bg-transparent p-0 hover:border-input" aria-label={t('navbar.openMenu')}>
                <Menu aria-hidden="true" />
              </Button>
            </DialogTrigger>
            </div>
          )}
          <DialogContent
            className="max-w-sm"
            onOpenAutoFocus={(event) => {
              if (menuTitle.current) {
                event.preventDefault()
                menuTitle.current.focus()
              }
            }}
            onCloseAutoFocus={(event) => {
              if (pendingAnchor.current) {
                const destination = pendingAnchor.current
                pendingAnchor.current = null
                if (destination === 'home') {
                  event.preventDefault()
                  logo.current?.focus({ preventScroll: true })
                  window.scrollTo({ top: 0, behavior: 'instant' })
                  return
                }
                const target = document.getElementById(destination)
                if (target) {
                  event.preventDefault()
                  target.focus({ preventScroll: true })
                  target.scrollIntoView()
                  return
                }
              }
              if (window.matchMedia(desktopQuery).matches) {
                event.preventDefault()
                logo.current?.focus()
              }
            }}
          >
            <DialogTitle ref={menuTitle} tabIndex={-1}>{t('navbar.menuTitle')}</DialogTitle>
            <DialogDescription>{t('navbar.comingSoon')}</DialogDescription>
            {navigation}
            {accountActions}
          </DialogContent>
        </Dialog>
      </div>
    </header>
  )
}

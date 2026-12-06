import { useTranslation } from 'react-i18next'
import { Logo } from '@/components/common/Logo'

const platformLinks = ['features', 'workflow', 'why-us', 'pricing'] as const

const linkClass = 'focus-ring inline-block rounded-sm hover:text-primary hover:underline underline-offset-4'

export function LandingFooter() {
  const { t } = useTranslation('landing')

  return (
    <footer className="border-t border-border bg-card">
      <div className="landing-container pt-5 sm:pt-6">
        <nav aria-label={t('footer.navigation')} className="grid grid-cols-2 gap-x-4 gap-y-6 lg:grid-cols-[1.5fr_1fr_1fr_1fr] lg:gap-x-8">
          <div className="col-span-2 min-w-0 md:col-span-1">
            <Logo className="w-40 max-w-full" />
            <p className="mt-3 max-w-xs text-sm leading-relaxed text-muted-foreground">{t('footer.description')}</p>
          </div>
          <div className="min-w-0">
            <h2 className="text-sm font-bold">{t('footer.platform')}</h2>
            <ul className="mt-3 space-y-2 text-sm text-muted-foreground">
              {platformLinks.map((target) => (
                <li key={target}><a href={`#${target}`} className={linkClass}>{t(`navbar.${target}`)}</a></li>
              ))}
            </ul>
          </div>
          <div className="min-w-0">
            <h2 className="text-sm font-bold">{t('footer.resources')}</h2>
            <ul className="mt-3 space-y-2 text-sm text-muted-foreground">
              <li><a href="#security" className={linkClass}>{t('security.eyebrow')}</a></li>
              <li><a href="#faq" className={linkClass}>{t('navbar.faq')}</a></li>
              <li><span role="link" aria-disabled="true" aria-describedby="footer-availability">{t('navbar.support')}</span></li>
            </ul>
          </div>
          <div className="min-w-0">
            <h2 className="text-sm font-bold">{t('footer.getStarted')}</h2>
            <ul className="mt-3 space-y-2 text-sm text-muted-foreground">
              <li><span role="link" aria-disabled="true" aria-describedby="footer-availability">{t('hero.join')}</span></li>
              <li><span role="link" aria-disabled="true" aria-describedby="footer-availability">{t('navbar.signIn')}</span></li>
            </ul>
            <p id="footer-availability" className="mt-2 text-xs text-muted-foreground">{t('footer.availability')}</p>
          </div>
        </nav>
        <div className="mt-4 flex flex-wrap justify-between gap-x-6 gap-y-2 border-t border-border py-3 text-xs text-muted-foreground">
          <p>{t('footer.copyright', { year: new Date().getFullYear() })}</p>
          <p>{t('footer.academic')}</p>
        </div>
      </div>
    </footer>
  )
}

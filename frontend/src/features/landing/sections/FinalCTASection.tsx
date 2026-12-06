import { ArrowUpRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { Logo } from '@/components/common/Logo'
import { Button } from '@/components/ui/button'

export function FinalCTASection() {
  const { t } = useTranslation('landing')

  return (
    <section id="join" tabIndex={-1} aria-labelledby="join-title" className="focus-ring landing-container landing-final-wrap">
      <div className="landing-final">
        <div className="contents">
          <Logo variant="symbol" alt="" className="landing-final-logo size-14 sm:size-16" />
          <div className="landing-final-body">
            <h2 id="join-title" className="text-[clamp(1.2rem,2.1vw,1.65rem)] leading-tight font-extrabold">{t('finalCTA.title')}</h2>
            <p className="mt-1 text-sm text-muted-foreground">{t('finalCTA.description')}</p>
            <p className="mt-2 text-xs font-semibold">{t('finalCTA.tagline')}</p>
          </div>
          <div className="landing-final-actions">
            <div className="flex flex-wrap gap-2">
              <Button asChild variant="gradient" className="rounded-full"><Link to="/join">{t('hero.join')} <ArrowUpRight aria-hidden="true" /></Link></Button>
              <Button disabled aria-describedby="join-availability" variant="outline" className="rounded-full">{t('navbar.support')}</Button>
            </div>
            <p id="join-availability" className="mt-2 text-xs text-muted-foreground">{t('finalCTA.availability')}</p>
          </div>
        </div>
      </div>
    </section>
  )
}

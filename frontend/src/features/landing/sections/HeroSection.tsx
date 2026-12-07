import { ArrowDown, ArrowUpRight, Check, Sparkles } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { Button } from '@/components/ui/button'
import { HeroVisual } from '@/features/landing/components/HeroVisual'

const highlights = ['assistance', 'humanApproval', 'teams'] as const

export function HeroSection() {
  const { t } = useTranslation('landing')

  return (
    <section aria-labelledby="landing-hero-title" className="landing-hero">
      <div className="min-w-0">
        <p className="landing-hero-badge inline-flex items-center gap-2 rounded-full border border-border bg-card px-3 py-1.5 text-xs font-semibold tracking-wide text-foreground sm:text-sm">
          <Sparkles aria-hidden="true" className="size-4 shrink-0 text-primary" />
          {t('hero.badge')}
        </p>
        <h1 id="landing-hero-title" className="landing-hero-title mt-5 font-extrabold">
          <span className="landing-hero-lead block">{t('hero.titleLead')}</span>{' '}
          <span className="landing-hero-accent block"><span className="landing-title-accent">{t('hero.titleAccent')}</span></span>
        </h1>
        <p className="landing-hero-description mt-4 max-w-xl text-base leading-relaxed text-muted-foreground">{t('hero.description')}</p>
        <div className="landing-hero-actions mt-7 flex flex-wrap items-center gap-3">
          <Button asChild variant="gradient" className="min-h-11 rounded-full">
            <Link to="/join">{t('hero.join')} <ArrowUpRight aria-hidden="true" /></Link>
          </Button>
          <Button asChild variant="outline" className="min-h-11 rounded-full">
            <a href="#features">{t('hero.explore')} <ArrowDown aria-hidden="true" /></a>
          </Button>
        </div>
        <ul role="list" className="mt-6 flex flex-wrap gap-x-4 gap-y-2 text-xs font-medium text-muted-foreground sm:text-sm lg:gap-x-3 lg:text-xs xl:flex-nowrap">
          {highlights.map((key) => (
            <li key={key} className="flex items-center gap-1.5">
              <Check aria-hidden="true" className="size-3.5 shrink-0 text-primary" />
              {t(`hero.highlights.${key}`)}
            </li>
          ))}
        </ul>
      </div>
      <HeroVisual />
    </section>
  )
}

import { ArrowDown, ArrowUpRight, Check, Sparkles } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Button } from '@/components/ui/button'
import { HeroVisual } from '@/features/landing/components/HeroVisual'

const highlights = ['assistance', 'humanApproval', 'teams'] as const

export function HeroSection() {
  const { t } = useTranslation('landing')

  return (
    <section aria-labelledby="landing-hero-title" className="landing-hero">
      <div className="min-w-0">
        <p className="inline-flex items-center gap-2 rounded-full border border-border bg-card px-3 py-1.5 text-xs font-semibold tracking-wide text-foreground sm:text-sm">
          <Sparkles aria-hidden="true" className="size-4 shrink-0 text-primary" />
          {t('hero.badge')}
        </p>
        <h1 id="landing-hero-title" className="landing-hero-title mt-5 font-extrabold">
          <span className="block">{t('hero.titleLead')}</span>{' '}
          <span className="landing-title-accent block">{t('hero.titleAccent')}</span>
        </h1>
        <p className="mt-4 max-w-xl text-base leading-relaxed text-muted-foreground">{t('hero.description')}</p>
        <div className="mt-7 flex flex-wrap items-center gap-3">
          <Button variant="gradient" disabled aria-describedby="landing-join-note" className="min-h-11 rounded-full disabled:opacity-90">
            {t('hero.join')} <ArrowUpRight aria-hidden="true" />
          </Button>
          <Button asChild variant="outline" className="min-h-11 rounded-full">
            <a href="#features">{t('hero.explore')} <ArrowDown aria-hidden="true" /></a>
          </Button>
        </div>
        <p id="landing-join-note" className="sr-only">{t('navbar.comingSoon')}</p>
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

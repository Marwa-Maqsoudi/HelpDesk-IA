import { BookOpen, Cpu, ChartNoAxesCombined, MessagesSquare, Tickets, Users } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Card, CardDescription, CardTitle } from '@/components/ui/card'

const features = [
  { key: 'tickets', icon: Tickets },
  { key: 'assistance', icon: Cpu },
  { key: 'knowledge', icon: BookOpen },
  { key: 'collaboration', icon: Users },
  { key: 'analytics', icon: ChartNoAxesCombined },
  { key: 'portal', icon: MessagesSquare },
] as const

export function FeaturesSection() {
  const { t } = useTranslation('landing')

  return (
    <section id="features" tabIndex={-1} aria-labelledby="features-title" className="focus-ring landing-container landing-block">
      <header className="mx-auto mb-5 max-w-2xl text-center">
        <p className="mb-2 text-xs font-bold tracking-widest text-primary uppercase">
          {t('features.eyebrow')}
        </p>
        <h2 id="features-title" className="landing-heading">
          {t('features.title')}
        </h2>
        <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{t('features.description')}</p>
      </header>
      <ul className="grid gap-3 sm:grid-cols-2 sm:gap-4 lg:grid-cols-3">
        {features.map(({ key, icon: Icon }) => (
          <li key={key} className="min-w-0">
            <Card className="landing-feature-card flex h-full items-start gap-3 p-4">
              <span className="landing-feature-icon shrink-0">
                <Icon aria-hidden="true" className="size-8 sm:size-9" strokeWidth={1.75} />
              </span>
              <div className="min-w-0"><CardTitle>{t(`features.items.${key}.title`)}</CardTitle>
              <CardDescription className="mt-1 leading-snug">{t(`features.items.${key}.description`)}</CardDescription></div>
            </Card>
          </li>
        ))}
      </ul>
    </section>
  )
}

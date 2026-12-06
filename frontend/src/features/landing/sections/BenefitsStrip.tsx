import { ListChecks, ShieldCheck, Users, Zap } from 'lucide-react'
import { useTranslation } from 'react-i18next'

const benefits = [
  { key: 'faster', icon: Zap },
  { key: 'organized', icon: ListChecks },
  { key: 'collaboration', icon: Users },
  { key: 'humanControl', icon: ShieldCheck },
] as const

export function BenefitsStrip() {
  const { t } = useTranslation('landing')

  return (
    <section aria-labelledby="benefits-title" className="landing-benefits">
      <h2 id="benefits-title" className="sr-only">{t('benefits.title')}</h2>
      <ul className="landing-container grid grid-cols-2 lg:grid-cols-4">
        {benefits.map(({ key, icon: Icon }) => (
          <li key={key} className="landing-benefit flex min-w-0 items-start gap-2 py-3 sm:gap-3 sm:py-4">
            <Icon aria-hidden="true" className="landing-feature-icon size-7 shrink-0 sm:size-8" />
            <div className="min-w-0">
              <h3 className="text-sm leading-snug font-bold">{t(`benefits.items.${key}.title`)}</h3>
              <p className="text-xs leading-relaxed text-muted-foreground">{t(`benefits.items.${key}.description`)}</p>
            </div>
          </li>
        ))}
      </ul>
    </section>
  )
}

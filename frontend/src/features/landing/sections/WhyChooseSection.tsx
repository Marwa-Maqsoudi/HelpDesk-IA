import { Gem, HeartHandshake, Layers, Rocket } from 'lucide-react'
import { useTranslation } from 'react-i18next'

const benefits = [
  { key: 'time', icon: Rocket },
  { key: 'reliable', icon: Gem },
  { key: 'customers', icon: HeartHandshake },
  { key: 'growth', icon: Layers },
] as const

export function WhyChooseSection() {
  const { t } = useTranslation('landing', { keyPrefix: 'why' })

  return (
    <section id="why-us" tabIndex={-1} aria-labelledby="why-title" className="landing-pair-section focus-ring">
      <h2 className="landing-heading" id="why-title">{t('title')}</h2>
      <ul className="mt-5 grid gap-x-5 gap-y-5 min-[24rem]:grid-cols-2">
        {benefits.map(({ key, icon: Icon }) => (
          <li key={key} className="landing-reason flex items-start gap-3">
            <Icon aria-hidden="true" className="landing-feature-icon size-8 shrink-0" strokeWidth={1.7} />
            <div>
              <h3 className="font-bold">{t(`${key}.title`)}</h3>
              <p className="mt-1 text-sm leading-snug text-muted-foreground">{t(`${key}.description`)}</p>
            </div>
          </li>
        ))}
      </ul>
    </section>
  )
}

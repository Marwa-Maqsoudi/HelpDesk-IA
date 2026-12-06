import { Activity, Building2, ChevronDown, ClipboardList, LockKeyhole, MailCheck, Server, ShieldCheck } from 'lucide-react'
import { useTranslation } from 'react-i18next'

const controls = [
  { key: 'controls.isolation', icon: Building2 },
  { key: 'controls.access', icon: LockKeyhole },
  { key: 'controls.oversight', icon: ShieldCheck },
  { key: 'controls.audit', icon: ClipboardList },
] as const

const safeguards = [
  { key: 'safeguards.local', icon: Server },
  { key: 'safeguards.tracking', icon: MailCheck },
  { key: 'safeguards.monitoring', icon: Activity },
] as const

function SecurityVisual() {
  return (
    <svg aria-hidden="true" focusable="false" viewBox="0 0 180 205" className="security-shield">
      <defs>
        <linearGradient id="trust-face" x2=".9" y2="1">
          <stop stopColor="#488aff" /><stop offset=".43" stopColor="#2358c9" /><stop offset="1" stopColor="#0b235d" />
        </linearGradient>
        <linearGradient id="trust-rim" x2=".86" y2="1">
          <stop stopColor="#e7f2ff" /><stop offset=".28" stopColor="#96c3ff" /><stop offset=".72" stopColor="#4778d2" /><stop offset="1" stopColor="#bb254b" />
        </linearGradient>
        <linearGradient id="trust-side" x2=".35" y2="1">
          <stop stopColor="#5689e7" /><stop offset=".54" stopColor="#173c8b" /><stop offset="1" stopColor="#081a48" />
        </linearGradient>
        <linearGradient id="trust-lock" x2=".55" y2="1">
          <stop stopColor="#fff" /><stop offset=".75" stopColor="#edf5ff" /><stop offset="1" stopColor="#b9d4fa" />
        </linearGradient>
        <radialGradient id="trust-shadow"><stop stopColor="#143c91" stopOpacity=".43" /><stop offset="1" stopColor="#143c91" stopOpacity="0" /></radialGradient>
      </defs>
      <ellipse cx="92" cy="183" rx="76" ry="17" fill="url(#trust-shadow)" />
      <path d="M83 14l13-3c21 16 43 24 70 29v52c0 41-29 71-73 91l-10 3Z" fill="url(#trust-side)" />
      <path d="M153 46l12-5v52c0 37-26 67-66 88l-8-1c38-23 62-51 62-87Z" fill="#091f51" opacity=".52" />
      <path d="M83 14c21 17 44 25 70 30v49c0 40-28 71-70 92-42-21-69-52-69-92V44c25-5 48-13 69-30Z" fill="url(#trust-rim)" />
      <path d="M83 28c17 13 36 21 57 26v39c0 34-23 59-57 77-34-18-56-43-56-77V54c20-5 39-13 56-26Z" fill="url(#trust-face)" stroke="#102e76" />
      <path d="M28 55C49 50 67 42 83 29v139c-32-18-54-44-55-75Z" fill="#c6e2ff" opacity=".12" />
      <path d="M82 20C63 33 43 41 20 47v40" fill="none" stroke="#edf7ff" strokeOpacity=".7" strokeWidth="1.75" strokeLinecap="round" />
      <path d="M146 95c-3 33-25 62-56 80" fill="none" stroke="#ff1744" strokeOpacity=".45" strokeWidth="1.3" strokeLinecap="round" />
      <path d="M71 91V80a14 14 0 0 1 28 0v11" fill="none" stroke="#123579" strokeOpacity=".7" strokeWidth="8" strokeLinecap="round" transform="translate(2 2)" />
      <path d="M69 91V79a14 14 0 0 1 28 0v12" fill="none" stroke="url(#trust-lock)" strokeWidth="7" strokeLinecap="round" />
      <rect x="63" y="93" width="47" height="38" rx="8" fill="#13377c" opacity=".67" />
      <rect x="60" y="89" width="47" height="38" rx="8" fill="url(#trust-lock)" />
      <path d="M83.5 103v12" stroke="#2158c9" strokeWidth="5" strokeLinecap="round" />
    </svg>
  )
}

export function SecuritySection() {
  const { t } = useTranslation('landing', { keyPrefix: 'security' })

  return (
    <section id="security" tabIndex={-1} aria-labelledby="security-title" className="landing-pair-section focus-ring">
      <div className="security-layout">
        <SecurityVisual />
        <div className="min-w-0">
          <h2 id="security-title" className="landing-heading">{t('title')}</h2>
          <p className="mt-2 text-sm leading-snug text-muted-foreground">{t('visual.description')}</p>
          <ul className="mt-3 grid gap-1.5">
            {[...controls, ...safeguards].map(({ key, icon: Icon }) => {

              return (
                <li key={key}>
                  <details className="security-detail">
                    <summary className="focus-ring flex cursor-pointer items-center gap-2 rounded-sm text-sm font-semibold">
                      <Icon aria-hidden="true" className="size-4 shrink-0 text-primary" />
                      {t(`${key}.title`)}
                      <ChevronDown aria-hidden="true" className="security-chevron size-3.5 shrink-0 text-primary" />
                    </summary>
                    <p className="py-1 pl-6 text-xs leading-relaxed text-muted-foreground">{t(`${key}.description`)}</p>
                  </details>
                </li>
              )
            })}
          </ul>
        </div>
      </div>
    </section>
  )
}

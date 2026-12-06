import { lazy, Suspense } from 'react'
import { useTranslation } from 'react-i18next'
import { ApiHealthCheck } from '@/components/common/ApiHealthCheck'
import favicon from '@/assets/branding/favicon.svg'
import { LoadingSpinner } from '@/components/common/LoadingSpinner'
import { Logo, type LogoTheme, type LogoVariant } from '@/components/common/Logo'
import { PageHeader } from '@/components/common/PageHeader'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { ArrowDown, ArrowUpRight } from 'lucide-react'

const logos = [
  { variant: 'horizontal', theme: 'dark', label: 'logos.horizontalDark' },
  { variant: 'horizontal', theme: 'light', label: 'logos.horizontalLight' },
  { variant: 'vertical', theme: 'dark', label: 'logos.verticalDark' },
  { variant: 'vertical', theme: 'light', label: 'logos.verticalLight' },
  { variant: 'symbol', theme: 'dark', label: 'logos.symbol' },
] as const satisfies readonly { variant: LogoVariant; theme: LogoTheme; label: string }[]

const colors = [
  ['colors.blue', '#2563EB'], ['colors.red', '#FF1744'], ['colors.purple', '#9333EA'],
  ['colors.darkBackground', '#101116'], ['colors.darkSurface', '#1C2029'], ['colors.lightBackground', '#F4F6FA'],
  ['colors.lightSurface', '#FFFFFF'], ['colors.success', '#16A34A'], ['colors.warning', '#F59E0B'],
] as const

const logoSize = { horizontal: 'w-full max-w-56', vertical: 'w-full max-w-40', symbol: 'w-24' }

const logoSurface = 'flex min-h-44 flex-col rounded-xl border border-border bg-card p-4 text-muted-foreground'

const navigation = [['brandNav', '#marque'], ['foundationsNav', '#fondations'], ['components', '#composants']] as const
const DesignSystemPreview = lazy(() => import('@/pages/DesignSystemPreview').then(
  ({ DesignSystemPreview }) => ({ default: DesignSystemPreview }),
))

export function DesignSystemPage() {
  const { t } = useTranslation('design-system')

  return (
    <div>
      <nav className="mx-auto flex max-w-7xl flex-wrap gap-4 px-5 py-3 text-sm text-muted-foreground sm:px-8" aria-label={t('navigation')}>
        {navigation.map(([label, href]) => <a key={href} href={href} className="focus-ring interactive rounded-sm hover:text-foreground">{t(label)}</a>)}
      </nav>
        <section className="theme-surface relative isolate overflow-hidden bg-background text-foreground">
          <div aria-hidden="true" className="bg-hero-glow pointer-events-none absolute inset-0 -z-10" />
          <div className="mx-auto grid max-w-7xl items-center gap-6 px-5 py-section sm:px-8 md:grid-cols-[1fr_290px] lg:grid-cols-[1fr_360px]">
            <div>
              <div aria-hidden="true" className="mb-6 h-1 w-16 rounded-full bg-signature" />
              <PageHeader title={t('title')} description={t('intro')} />
              <div className="mt-6 flex flex-wrap gap-3">
                <Button asChild variant="gradient"><a href="#composants">{t('explore')} <ArrowDown aria-hidden="true" /></a></Button>
                <Button asChild variant="outline"><a href="#fondations">{t('viewFoundations')} <ArrowUpRight aria-hidden="true" /></a></Button>
              </div>
            </div>
            <div className="hidden justify-center md:flex">
              <div className="theme-surface grid aspect-square w-60 place-items-center rounded-[2rem] border border-border bg-card/60 shadow-glow lg:w-72">
                <Logo variant="symbol" alt="" className="w-2/3" />
              </div>
            </div>
          </div>
          <div aria-hidden="true" className="h-1 bg-signature" />
        </section>

        <div className="mx-auto max-w-7xl space-y-section px-5 py-section sm:px-8">
          <section id="marque" aria-labelledby="branding-title" className="scroll-mt-6">
            <h2 id="branding-title" className="mb-5 text-2xl font-bold tracking-tight sm:text-3xl">{t('branding')}</h2>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {logos.map(({ variant, theme, label }) => (
                <figure key={label} data-theme={theme} className={logoSurface}>
                  <figcaption className="text-xs font-semibold">{t(label)}</figcaption>
                  <div className="grid flex-1 place-items-center py-3"><Logo variant={variant} theme={theme} className={logoSize[variant]} /></div>
                </figure>
              ))}
              <figure data-theme="dark" className={logoSurface}>
                <figcaption className="text-xs font-semibold">{t('logos.favicon', { size: 512 })}</figcaption>
                <div className="grid flex-1 place-items-center py-3"><img src={favicon} alt={t('logos.faviconAlt')} className="w-24" /></div>
              </figure>
            </div>
          </section>

          <section id="fondations" aria-labelledby="foundations-title" className="scroll-mt-6">
            <h2 id="foundations-title" className="mb-5 text-2xl font-bold tracking-tight sm:text-3xl">{t('foundations')}</h2>
            <div className="grid gap-4 lg:grid-cols-[1.3fr_1fr]">
              <Card className="p-panel">
                <h3 className="mb-4 text-lg font-semibold">{t('palette')}</h3>
                <ul className="grid grid-cols-2 gap-2 sm:grid-cols-3">
                  {colors.map(([label, hex]) => (
                    <li key={hex} className="flex items-center gap-2 rounded-lg border border-border px-2 py-2.5">
                      <span aria-hidden="true" className="size-6 shrink-0 rounded-md border border-border" style={{ backgroundColor: hex }} />
                      <div><p className="text-xs font-semibold">{t(label)}</p><p className="font-mono text-[11px] text-muted-foreground">{hex}</p></div>
                    </li>
                  ))}
                </ul>
                <div aria-label={t('signature')} role="img" className="mt-4 h-3 rounded-full bg-signature" />
              </Card>
              <Card className="p-panel">
                <h3 className="mb-4 text-lg font-semibold">{t('typography')}</h3>
                <p className="font-heading text-[clamp(1.65rem,4vw,2.75rem)] leading-tight font-extrabold tracking-tight">Plus Jakarta Sans</p>
                <p className="mt-1 text-sm text-muted-foreground">{t('headingUsage')}</p>
                <div className="my-4 h-px bg-border" />
                <p className="text-xl font-semibold">Inter</p>
                <p className="mt-1 text-sm leading-relaxed text-muted-foreground">{t('bodyUsage')}</p>
                <p className="mt-3 text-sm font-semibold tabular-nums">0123456789</p>
              </Card>
            </div>
          </section>

          <ApiHealthCheck />

          <section id="composants" aria-labelledby="components-title" className="scroll-mt-6">
            <h2 id="components-title" className="mb-2 text-2xl font-bold tracking-tight sm:text-3xl">{t('components')}</h2>
            <p className="mb-5 text-sm text-muted-foreground">{t('gallery')}</p>
            <div className="space-y-5">
              <Suspense fallback={<LoadingSpinner label={t('galleryLoading')} />}>
                <DesignSystemPreview theme="light" />
                <DesignSystemPreview theme="dark" />
              </Suspense>
            </div>
          </section>
        </div>
    </div>
  )
}

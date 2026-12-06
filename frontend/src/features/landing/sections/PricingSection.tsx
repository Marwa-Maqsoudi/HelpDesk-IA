import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { Check, ChevronDown, Crown, Rocket } from 'lucide-react'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCaption, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { resolveLanguage } from '@/locales/i18n'
import { getPlans, plansQueryKey } from '@/services/api/plans'
import type { Plan } from '@/types/plan'
import { cn } from '@/utils/cn'
import { formatNumber } from '@/utils/format'

const quotas = ['tickets', 'documents', 'owners', 'admins', 'agents'] as const
const capabilities = ['classification', 'rag', 'generation', 'human_review'] as const

export function PricingSection() {
  const { t, i18n } = useTranslation('landing', { keyPrefix: 'pricing' })
  const language = resolveLanguage(i18n.resolvedLanguage)
  const query = useQuery({
    queryKey: plansQueryKey,
    queryFn: ({ signal }) => getPlans(signal),
    staleTime: 5 * 60_000,
  })
  const plans = query.data ?? []
  const refresh = () => { void query.refetch() }
  const price = (plan: Plan) => formatNumber(Number(plan.price), language, {
    style: 'currency', currency: plan.currency, currencyDisplay: 'code',
  })
  const inclusion = (included: boolean) => t(included ? 'included' : 'excluded')
  const rows: { key: string; label: string; value: (plan: Plan) => string }[] = [
    { key: 'price', label: t('rows.price'), value: price },
    ...quotas.map((key) => ({ key, label: t(`rows.${key}`), value: (plan: Plan) => formatNumber(plan[key], language) })),
    ...capabilities.map((key) => ({ key, label: t(`rows.${key}`), value: (plan: Plan) => inclusion(plan.capabilities[key]) })),
    { key: 'portal', label: t('rows.portal'), value: () => inclusion(true) },
    { key: 'dashboard', label: t('rows.dashboard'), value: (plan) => t(`dashboard.${plan.dashboard}`) },
    { key: 'statistics', label: t('rows.statistics'), value: (plan) => inclusion(plan.code === 'pro') },
    { key: 'exports', label: t('rows.exports'), value: (plan) => inclusion(plan.code === 'pro') },
  ]

  return (
    <section id="pricing" tabIndex={-1} aria-labelledby="pricing-title" className="focus-ring landing-pair-section">
      <div className="min-w-0">
        <header className="mb-4">
          <h2 id="pricing-title" className="landing-heading">{t('title')}</h2>
          <p className="mt-2 text-sm text-muted-foreground">{t('description')}</p>
        </header>

        {query.isFetching && plans.length === 0 && (
          <div role="status" aria-label={t('loading')} className="grid gap-3 min-[24rem]:grid-cols-2">
            {[0, 1].map((item) => (
              <Card key={item} className="space-y-4 p-4 shadow-none">
                <Skeleton className="h-6 w-20" /><Skeleton className="h-10 w-36" />
                <Skeleton className="h-36 w-full" /><Skeleton className="h-10 w-full" />
              </Card>
            ))}
          </div>
        )}
        {query.isError && !query.isFetching && (
          <ErrorState title={t('unavailable')} description={t('errorHelp')} onRetry={refresh} />
        )}
        {query.isSuccess && plans.length === 0 && !query.isFetching && (
          <EmptyState title={t('empty')} description={t('emptyHelp')}
            action={<Button variant="outline" onClick={refresh}>{t('retry')}</Button>} />
        )}
        {plans.length > 0 && (
          <>
            {plans.length === 1 && (
              <p role="status" className="mb-4 rounded-lg border border-border bg-card p-3 text-sm text-muted-foreground">{t('partial')}</p>
            )}
            <div className="grid gap-3 min-[24rem]:grid-cols-2">
              {plans.map((plan) => (
                <Card key={plan.code} className={cn('landing-plan-card flex min-w-0 flex-col p-3.5 shadow-none', plan.code === 'pro' && 'landing-pro-card')}>
                  <header className="space-y-2">
                    <h3 className="flex items-center gap-2 text-lg font-extrabold [overflow-wrap:anywhere]">{plan.code === 'pro' ? <Crown aria-hidden="true" className="landing-red size-5 shrink-0" /> : <Rocket aria-hidden="true" className="size-5 shrink-0 text-primary" />}{plan.name}</h3>
                    <p className="flex flex-wrap items-baseline gap-x-2">
                      <span className="landing-plan-price font-heading font-extrabold tracking-tight tabular-nums [overflow-wrap:anywhere]">{price(plan)}</span>
                      <span className="text-sm text-muted-foreground">{t('perMonth')}</span>
                    </p>
                    <Badge className="whitespace-normal">{t(`dashboard.${plan.dashboard}`)}</Badge>
                  </header>
                  <dl className="my-2.5 space-y-1 border-y border-border py-2.5 text-sm">
                    {quotas.map((key) => (
                      <div key={key} className="flex items-baseline justify-between gap-2">
                        <dt className="text-muted-foreground">{t(`rows.${key}`)}</dt>
                        <dd className="shrink-0 font-semibold tabular-nums">{formatNumber(plan[key], language)}</dd>
                      </div>
                    ))}
                  </dl>
                  <ul role="list" className="mb-3 space-y-1 text-sm">
                    {capabilities.filter((key) => plan.capabilities[key]).map((key) => (
                      <li key={key} className="flex gap-2"><Check aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-success" />{t(`rows.${key}`)}</li>
                    ))}
                    {plan.code === 'pro' && (['statistics', 'exports'] as const).map((key) => (
                      <li key={key} className="flex gap-2"><Check aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-success" />{t(`rows.${key}`)}</li>
                    ))}
                  </ul>
                  <Button disabled variant={plan.code === 'pro' ? 'gradient' : 'outline'} aria-describedby="pricing-cta-note" className="mt-auto w-full rounded-full">
                    {t(`cta.${plan.code}`)}
                  </Button>
                </Card>
              ))}
            </div>
            <p id="pricing-cta-note" className="mt-3 text-sm text-muted-foreground">{t('ctaNote')}</p>
            {plans.length === 2 && (
              <details className="landing-comparison mt-4 rounded-lg border border-border bg-card">
                <summary className="focus-ring flex cursor-pointer items-center justify-between rounded-lg px-3 py-2 text-sm font-bold">{t('comparison')} <ChevronDown aria-hidden="true" className="size-4" /></summary>
                <Table className="table-fixed [overflow-wrap:anywhere]">
                  <TableCaption className="sr-only">{t('comparison')}</TableCaption>
                  <TableHeader>
                    <TableRow>
                      <TableHead className="w-[42%] px-2 whitespace-normal sm:px-4">{t('feature')}</TableHead>
                      {plans.map((plan) => <TableHead key={plan.code} className="px-2 whitespace-normal sm:px-4">{plan.name}</TableHead>)}
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {rows.map(({ key, label, value }) => (
                      <TableRow key={key}>
                        <th scope="row" className="px-2 py-2 font-medium sm:px-4">{label}</th>
                        {plans.map((plan) => <TableCell key={plan.code} className="px-2 py-2 sm:px-4">{value(plan)}</TableCell>)}
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </details>
            )}
          </>
        )}
        <p className="mt-3 text-xs text-muted-foreground">{t('academic')}</p>
      </div>
    </section>
  )
}

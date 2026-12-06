import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { PageHeader } from '@/components/common/PageHeader'
import { Button } from '@/components/ui/button'

function RouteFeedback({ type }: { type: 'notFound' | 'navigation' }) {
  const { t } = useTranslation('errors')
  const { t: common } = useTranslation('common')

  return (
    <section className="mx-auto max-w-4xl px-5 py-section sm:px-8">
      <PageHeader title={t(`route.${type}.title`)} description={t(`route.${type}.description`)} />
      <Button asChild className="mt-6"><Link to="/">{common('navigation.home')}</Link></Button>
    </section>
  )
}

export function NotFoundPage() {
  return <RouteFeedback type="notFound" />
}

export function NavigationErrorPage() {
  return <main><RouteFeedback type="navigation" /></main>
}

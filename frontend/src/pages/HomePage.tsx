import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { PageHeader } from '@/components/common/PageHeader'
import { Button } from '@/components/ui/button'

export function HomePage() {
  const { t } = useTranslation('common')

  return (
    <section className="mx-auto max-w-7xl px-5 py-section sm:px-8">
      <PageHeader title="HelpDesk IA" description={t('home.description')} />
      <Button asChild className="mt-6"><Link to="/design-system">{t('navigation.designSystem')}</Link></Button>
    </section>
  )
}

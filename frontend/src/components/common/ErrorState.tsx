import { TriangleAlert } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'

export function ErrorState({ title, description, onRetry }: { title: string; description: string; onRetry?: () => void }) {
  const { t } = useTranslation('common')
  return (
    <Alert role="alert" className="grid grid-cols-[auto_1fr] gap-3">
      <TriangleAlert aria-hidden="true" className="mt-0.5 size-4" />
      <div>
        <AlertTitle>{title}</AlertTitle>
        <AlertDescription>{description}</AlertDescription>
        {onRetry && <Button variant="outline" className="mt-3" onClick={onRetry}>{t('retry')}</Button>}
      </div>
    </Alert>
  )
}

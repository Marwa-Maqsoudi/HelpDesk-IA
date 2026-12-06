import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { LoadingSpinner } from '@/components/common/LoadingSpinner'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { checkHealth, healthQueryKey } from '@/services/api/health'
import { normalizeApiError } from '@/services/api/errors'

export function ApiHealthCheck() {
  const { t } = useTranslation('design-system')
  const { t: errors } = useTranslation('errors')
  const { t: validation } = useTranslation('validation')
  const { t: common } = useTranslation('common')
  const query = useQuery({ queryKey: healthQueryKey, queryFn: ({ signal }) => checkHealth(signal) })
  const kind = query.error ? normalizeApiError(query.error).kind : null
  const message = kind === 'validation' ? validation('invalidFields') : kind ? errors(`api.${kind}`) : null

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t('health.title')}</CardTitle>
        <CardDescription>{t('health.description')}</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-wrap items-center gap-3">
        {query.isFetching ? <LoadingSpinner label={t('health.loading')} /> : (
          <div role="status">
            {query.isSuccess
              ? <Badge tone="success">{t('health.connected')}</Badge>
              : <><Badge tone="danger">{t('health.unavailable')}</Badge>{message && <p className="mt-2 text-sm text-muted-foreground">{message}</p>}</>}
          </div>
        )}
        {query.isError && <Button variant="outline" disabled={query.isFetching} onClick={() => void query.refetch()}>{common('retry')}</Button>}
      </CardContent>
    </Card>
  )
}

import { CheckCircle2, ChevronLeft, ChevronRight, History, Sparkles, Ticket } from 'lucide-react'
import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { ErrorState } from '@/components/common/ErrorState'
import { EmptyState } from '@/components/common/EmptyState'
import { Button } from '@/components/ui/button'
import { ApiError } from '@/services/api/errors'

export function QueryError({ error, retry }: { error: unknown; retry?: () => void }) {
  const { t } = useTranslation('agent')
  const status = error instanceof ApiError ? error.status : undefined
  const code = error instanceof ApiError ? error.code : undefined
  const key = code === 'answer_sources_changed' ? 'conflictSources'
    : code === 'answer_stale' ? 'conflictAnswer'
    : status === 403 ? 'forbidden' : status === 404 ? 'missing' : status === 409 ? 'conflict'
    : status === 422 ? 'validationError' : status === 429 ? 'rateLimit' : 'error'
  return <ErrorState title={t('problem')} description={t(key)} onRetry={status === 403 || status === 404 ? undefined : retry} />
}

export function Empty() {
  const { t } = useTranslation('agent')
  return <EmptyState title={t('empty')} description={t('emptyDescription')} />
}

export function Panel({ title, children, icon, action }: { title: string; children: ReactNode; icon?: ReactNode; action?: ReactNode }) {
  return <section className="agent-panel"><header className="agent-panel-heading"><h2>{icon}{title}</h2>{action}</header>{children}</section>
}

export function Pager({ page, count, previous, next }: { page: number; count: number; previous?: () => void; next?: () => void }) {
  const { t } = useTranslation('agent')
  if (page === 1 && !previous && !next) return null
  return <nav className="agent-pager" aria-label={t('pagination')}>
    <span>{t('visibleCount', { count })}</span>
    <div className="agent-actions">
      <Button variant="outline" disabled={!previous} onClick={previous}><ChevronLeft />{t('previous')}</Button>
      <span aria-current="page">{t('pageNumber', { count: page })}</span>
      <Button variant="outline" disabled={!next} onClick={next}>{t('next')}<ChevronRight /></Button>
    </div>
  </nav>
}

export function TimelineMark({ kind }: { kind: string }) {
  const completed = ['published', 'closed', 'answer_validated'].includes(kind)
  const automatic = kind.startsWith('processing_') || ['classified', 'retrieved'].includes(kind)
  const Icon = completed ? CheckCircle2 : automatic ? Sparkles : kind === 'created' ? Ticket : History
  return <span className="agent-timeline-mark" data-tone={completed ? 'success' : automatic ? 'ai' : 'default'}><Icon aria-hidden="true" /></span>
}
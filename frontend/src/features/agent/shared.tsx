import { CheckCircle2, ChevronLeft, ChevronRight, History, Sparkles, Ticket } from 'lucide-react'
import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { ErrorState } from '@/components/common/ErrorState'
import { EmptyState } from '@/components/common/EmptyState'
import { Button } from '@/components/ui/button'
import { ApiError } from '@/services/api/errors'

export function QueryError({ error, retry }: { error: unknown; retry?: () => void }) {
  const { t } = useTranslation('agent')
  const { t: feedback } = useTranslation('feedback')
  const status = error instanceof ApiError ? error.status : undefined
  const code = error instanceof ApiError ? error.code : undefined
  const key = code === 'answer_sources_changed' ? 'conflictSources'
    : code === 'answer_stale' ? 'conflictAnswer'
    : status === 403 ? 'forbidden' : status === 404 ? 'missing' : status === 409 ? 'conflict'
    : status === 422 ? 'validationError' : status === 429 ? 'rateLimit' : 'error'
  const kind = error instanceof ApiError ? error.kind : undefined
  const connection = kind === 'network' || kind === 'timeout'
  return <ErrorState title={connection ? feedback('networkTitle') : status === 401 ? feedback('sessionTitle') : t('problem')}
    description={connection ? feedback('networkError') : t(key)}
    onRetry={status !== undefined && status >= 400 && status < 500 && status !== 429 ? undefined : retry} />
}

export function Empty({ title }: { title?: string } = {}) {
  const { t } = useTranslation('agent')
  return <EmptyState title={title ?? t('empty')} description={t('emptyDescription')} />
}

export function Panel({ title, children, icon, action }: { title: ReactNode; children: ReactNode; icon?: ReactNode; action?: ReactNode }) {
  return <section className="agent-panel"><header className="agent-panel-heading"><h2>{icon}{title}</h2>{action}</header>{children}</section>
}

export function Pager({ page, count, previous, next, total, onPage, dashboard = false }: { page: number; count: number; previous?: () => void; next?: () => void; total?: number; onPage?: (page: number) => void; dashboard?: boolean }) {
  const { t } = useTranslation('agent')
  const last = total === undefined ? page : Math.max(1, Math.ceil(total / 10))
  const first = Math.max(1, page - 2)
  const choices = Array.from({ length: Math.min(last, page + 2) - first + 1 }, (_, index) => first + index)
  if (dashboard && page === 1 && !previous && !next) return null
  return <nav className={dashboard ? 'agent-pager' : 'agent-pager workspace-pager'} aria-label={t('pagination')}>
    <span aria-live="polite">{total === undefined || total === 0 ? t('visibleCount', { count }) : t('pageRange', { start: (page - 1) * 10 + 1, end: (page - 1) * 10 + count, total })}</span>
    <div className="agent-actions">
      <Button type="button" variant="outline" disabled={!previous} onClick={previous}><ChevronLeft />{t('previous')}</Button>
      {onPage && total !== undefined ? choices.map((number) => <Button type="button" key={number} variant={number === page ? 'secondary' : 'ghost'}
        aria-current={number === page ? 'page' : undefined} aria-label={t('pageNumber', { count: number })} onClick={() => onPage(number)}>{number}</Button>)
        : <span aria-current="page">{t('pageNumber', { count: page })}</span>}
      <Button type="button" variant="outline" disabled={!next} onClick={next}>{t('next')}<ChevronRight /></Button>
    </div>
  </nav>
}

export function TimelineMark({ kind }: { kind: string }) {
  const completed = ['published', 'closed', 'answer_validated'].includes(kind)
  const automatic = kind.startsWith('processing_') || ['classified', 'retrieved'].includes(kind)
  const Icon = completed ? CheckCircle2 : automatic ? Sparkles : kind === 'created' ? Ticket : History
  return <span className="agent-timeline-mark" data-tone={completed ? 'success' : automatic ? 'ai' : 'default'}><Icon aria-hidden="true" /></span>
}
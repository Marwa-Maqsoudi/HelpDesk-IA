import { useTranslation } from 'react-i18next'
import { Skeleton } from '@/components/ui/skeleton'

export function WorkspaceSkeleton({ kind }: { kind: 'dashboard' | 'table' | 'details' | 'cards' | 'inbox' | 'chart' }) {
  const { t } = useTranslation('common')
  const blocks = kind === 'dashboard' ? ['cards', 'chart', 'table'] : [kind]
  return <div role="status" aria-label={t('loading')} className="workspace-skeleton">
    {blocks.map((block) => <div key={block} aria-hidden="true" data-shape={block}>
      {Array.from({ length: block === 'cards' ? 4 : block === 'table' ? 5 : block === 'inbox' ? 3 : 1 }, (_, index) =>
        <Skeleton className="workspace-placeholder" key={index} />)}
    </div>)}
  </div>
}

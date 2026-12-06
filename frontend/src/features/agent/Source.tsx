import { FileText } from 'lucide-react'
import { useTranslation } from 'react-i18next'

export function Source({ name, page, section, text, score }: { name: string; page: number | null; section: string | null; text: string; score: number }) {
  const { t, i18n } = useTranslation('agent')
  return <details className="agent-source"><summary><FileText size={16} />{name}{page !== null && ` · ${t('pageNumber', { count: page })}`}</summary>
    {section && <p>{section}</p>}<p>{t('similarity', { score: new Intl.NumberFormat(i18n.language, { maximumFractionDigits: 4 }).format(score) })}</p>
    <p className="agent-text">{text}</p>
  </details>
}


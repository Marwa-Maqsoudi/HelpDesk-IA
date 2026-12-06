import { useTranslation } from 'react-i18next'
import { useOutletContext } from 'react-router-dom'
import type { Scope } from './api'

export function useAgent() {
  return useOutletContext<Scope>()
}

export function useDate() {
  const { i18n } = useTranslation()
  const formatter = new Intl.DateTimeFormat(i18n.language, { dateStyle: 'medium', timeStyle: 'short' })
  return (value: string) => formatter.format(new Date(value))
}

export function useRecordLabel() {
  const { t } = useTranslation('agent')
  return (kind: string) => t(`states.${kind}`, { defaultValue: t('stateUnknown') })
}

export const statuses = ['pending', 'in_progress', 'resolved', 'closed'] as const
export const priorities = ['critical', 'high', 'medium', 'low'] as const

export function ticketReference(id: number) {
  return `TK-${String(id).padStart(6, '0')}`
}

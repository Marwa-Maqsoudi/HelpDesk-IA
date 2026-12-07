import { useTranslation } from 'react-i18next'
import { useOrganization, orgPath, type Subscription } from '@/features/organization/api'

export type Plan = Subscription['plan']
export type Operation = 'upgrade' | 'renew'
export type Outcome = 'success' | 'failed'
export type Payment = {
  id: number
  operation: Operation
  status: Outcome
  amount: string
  currency: string
  reference: string
  created_at: string
  confirmed_at: string | null
  mode: 'academic'
  failure_code: 'simulated_payment_failed' | null
}

export function useBilling() {
  const scope = useOrganization()
  const { t, i18n } = useTranslation('billing')
  function money(value: string, currency = 'MAD') {
    return new Intl.NumberFormat(i18n.language, { style: 'currency', currency }).format(Number(value))
  }
  function date(value: string | null) {
    return value ? new Intl.DateTimeFormat(i18n.language, { dateStyle: 'medium', timeStyle: 'short', timeZone: 'UTC' }).format(new Date(value)) : t('notApplicable')
  }
  return { scope, t, money, date, base: orgPath(scope.org) + '/subscription' }
}

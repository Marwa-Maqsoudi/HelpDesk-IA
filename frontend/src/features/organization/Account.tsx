import { useTranslation } from 'react-i18next'
import { Notifications, Settings } from '@/features/agent/WorkspacePages'
import { orgKey, useOrganization } from './api'

export function OrganizationNotifications() {
  const scope = useOrganization()
  return <Notifications ticketBase="/organization/tickets" cacheScope={orgKey(scope)} />
}

export function OrganizationSettings() {
  const { t } = useTranslation('organization')
  const scope = useOrganization()
  return <Settings horizontal roleName={t(scope.role)} />
}

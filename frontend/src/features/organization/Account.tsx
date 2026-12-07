import { NotificationCenter } from '@/features/notifications/NotificationCenter'
import { useTranslation } from 'react-i18next'
import { Settings } from '@/features/agent/WorkspacePages'
import { useOrganization } from './api'

export function OrganizationNotifications() {
  return <NotificationCenter base="/organization" />
}

export function OrganizationSettings() {
  const { t } = useTranslation('organization')
  const scope = useOrganization()
  return <Settings horizontal roleName={t(scope.role)} />
}

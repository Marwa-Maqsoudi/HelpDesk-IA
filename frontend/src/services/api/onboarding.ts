import { api } from './client'
import { bearer } from './auth'

export type OrganizationRequest = { name: string; email: string; organization_type: string; description: string }

export async function requestOrganization(data: OrganizationRequest, signal: AbortSignal, visitor: { full_name: string; personal_email: string; password: string } | undefined, token?: string) {
  if (token) {
    await api.post('/organization-requests/', data, bearer(token, signal))
  } else if (visitor) {
    await api.post('/organization-requests/visitor', { ...data, ...visitor }, { signal })
  }
}

export type InvitationAction = 'accept' | 'register' | 'reactivate'

export async function acceptInvitation(action: InvitationAction, token: string, data: {full_name?: string; password?: string}, signal: AbortSignal, accessToken?: string) {
  await api.post(`/invitations/${action}`, { token, ...data }, action === 'accept' && accessToken ? bearer(accessToken, signal) : { signal })
}

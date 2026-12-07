import { createContext, useContext } from 'react'
import { queryOptions, useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '@/services/api/client'
import { bearer } from '@/services/api/auth'
import { expireIfCurrent, sessionSignal } from '@/stores/authStore'

export type Audience = 'organization' | 'personal' | 'platform'
export type InboxScope = { user: number; token: string; org?: number }
export type Notice = {
  id: number; kind: string; ticket_id: number | null; created_at: string; read_at: string | null
  scope: Audience; data: Record<string, unknown>
}
type Page = { items: Notice[]; next_cursor: number | null; unread_count: number }
export const InboxContext = createContext<{ scope: InboxScope; count?: number; recent: Notice[]; pending: boolean; error: boolean } | null>(null)
export function useInbox() {
  const value = useContext(InboxContext)
  if (!value) throw new Error('Missing inbox provider')
  return value
}
export function audiences(scope: InboxScope): Audience[] {
  return scope.org === undefined ? ['platform'] : ['organization', 'personal']
}
const inboxKey = (scope: InboxScope) => ['private', 'inbox', scope.user, scope.org ?? null] as const
const filters = (scope: InboxScope, audience: Audience) => ({ scope: audience, organization_id: audience === 'organization' ? scope.org : undefined })

async function inboxRequest<T>(scope: InboxScope, method: 'GET' | 'PATCH' | 'POST', url: string,
  params?: Record<string, unknown>, signal?: AbortSignal) {
  try {
    return (await api.request<T>({ ...bearer(scope.token, sessionSignal(signal ?? new AbortController().signal)), method, url, params })).data
  } catch (error) {
    expireIfCurrent(error, scope.token)
    throw error
  }
}

export function inboxPage(scope: InboxScope, audience: Audience, cursor?: number, unread = false) {
  return queryOptions({
    queryKey: [...inboxKey(scope), audience, cursor, unread],
    queryFn: ({ signal }) => inboxRequest<Page>(scope, 'GET', '/notifications',
      { ...filters(scope, audience), cursor, unread: unread || undefined, limit: 10 }, signal),
    staleTime: 8_000,
    refetchOnWindowFocus: 'always',
  })
}

export function useMark(scope: InboxScope) {
  const client = useQueryClient()
  return useMutation({
    gcTime: 0,
    mutationFn: async (action: number | Audience[]) => {
      if (typeof action === 'number') await inboxRequest(scope, 'PATCH', '/notifications/' + action + '/read')
      else {
        const results = await Promise.allSettled(action.map((audience) =>
          inboxRequest(scope, 'POST', '/notifications/read-all', filters(scope, audience))))
        const rejected = results.find((result) => result.status === 'rejected')
        if (rejected) throw rejected.reason
      }
    },
    onSettled: () => client.invalidateQueries({ queryKey: ['private', 'inbox', scope.user] }),
  })
}

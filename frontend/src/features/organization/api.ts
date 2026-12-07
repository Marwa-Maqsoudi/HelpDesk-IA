import { feedback, feedbackError } from '@/features/notifications/feedback'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useOutletContext } from 'react-router-dom'
import { api } from '@/services/api/client'
import { bearer } from '@/services/api/auth'
import { expireIfCurrent, sessionSignal } from '@/stores/authStore'
import type { Counts, Statistics, Ticket as AgentTicket } from '@/features/agent/api'

export type Context = { token: string; org: number; user: number; role: 'owner' | 'admin'; name: string }
export type Ticket = AgentTicket & { assigned_to: number | null }
export type Member = { id: number; user_id: number; role: 'owner' | 'admin' | 'member'; joined_at: string; is_active: boolean; quota_suspended: boolean }
export type MemberProfile = Member & { full_name: string; email: string; account_active: boolean; can_reactivate: boolean }
export type Invitation = { id: number; email: string; role: 'admin' | 'member'; status: string; expires_at: string }
export type Org = { name: string; email: string; organization_type: string; description: string; public_description: string | null; slug: string; logo_url: string | null; is_active: boolean }
export type Usage = {
  tickets: { limit: number; used: number; remaining: number; reset_at: string; over_limit: boolean }
  documents: Resource; admins: Resource; agents: Resource; required_actions: string[]
}
type Resource = { limit: number; operational: number; suspended: number; over_limit: boolean }
export type Subscription = {
  plan: { name: string; code: 'free' | 'pro'; price: string; currency: string; owners: number;
    tickets: number; documents: number; admins: number; agents: number; dashboard: string }
  starts_at: string; ends_at: string | null; cancel_at_end: boolean; can_renew: boolean
  status: 'active'; membership_suspended: boolean
}
export type Stats = {
  plan: 'free' | 'pro'; tickets: Counts; operational_tickets: Counts & { unassigned: number }; usage: Usage; operational_members: number
  documents: { total: number; suspended: number; operational_by_status: Record<string, number> }
  recent_tickets: Pick<Ticket, 'id' | 'subject' | 'assigned_to' | 'status' | 'urgency' | 'created_at' | 'updated_at'>[]
  advanced: (NonNullable<Statistics['advanced']> & {
    by_category: Record<string, number>; by_language: Record<string, number>; by_urgency: Record<string, number>
    agent_load: { agent_id: number; active_tickets: number; resolved_tickets: number }[]
    ai: { generated: number; abstentions: number; failed_attempts: number; exhausted_runs: number; failed_proposals: number }
  }) | null
}

export const orgPath = (id: number) => '/organizations/' + id
export const orgKey = (scope: Context) => ['private', 'organization', scope.org, scope.user, scope.role] as const
export const useOrganization = () => useOutletContext<Context>()

type Params = Record<string, string | number | boolean | undefined>

export async function request<T>(scope: Pick<Context, 'org' | 'token'>, method: string, url: string, options: {
  params?: Params; data?: unknown; signal?: AbortSignal; idempotencyKey?: string; file?: boolean; onUploadProgress?: (progress?: number) => void
} = {}) {
  try {
    const signal = sessionSignal(options.signal ?? new AbortController().signal)
    const credentials = bearer(scope.token, signal)
    return (await api.request<T>({
      ...credentials, url, method, data: options.data,
      headers: { ...credentials.headers, ...(options.idempotencyKey ? { 'Idempotency-Key': options.idempotencyKey } : {}) },
      onUploadProgress: options.onUploadProgress && ((event) => options.onUploadProgress?.(event.progress)),
      params: { organization_id: scope.org, ...options.params }, responseType: options.file ? 'blob' : 'json',
    })).data
  } catch (error) {
    expireIfCurrent(error, scope.token)
    throw error
  }
}

export function useRead<T>(url: string, params?: Params, watchDocuments = false) {
  const scope = useOrganization()
  return useQuery({
    queryKey: [...orgKey(scope), url, params],
    queryFn: ({ signal }) => request<T>(scope, 'GET', url, { signal, params }),
    refetchInterval: ({ state }) => watchDocuments && Array.isArray(state.data) &&
      state.data.some((item) => item.status === 'pending' || item.status === 'processing') ? 5000 : false,
  })
}

export function useMemberProfiles(enabled = true) {
  const scope = useOrganization()
  const path = orgPath(scope.org) + '/members/profiles'
  return useQuery({
    queryKey: [...orgKey(scope), path],
    queryFn: ({ signal }) => request<MemberProfile[]>(scope, 'GET', path, { signal }),
    enabled,
  })
}

export function useWrite() {
  const scope = useOrganization()
  const client = useQueryClient()
  return useMutation({
    gcTime: 0,
    mutationFn: (action: { url: string; method?: string; data?: unknown; version?: number; params?: Params }) =>
      request(scope, action.method ?? 'POST', action.url, { data: action.data, params: { ...action.params, expected_version: action.version } }),
    onSuccess: (_, { url }) => {
      feedback(url.endsWith('/assign') ? 'assignment' : url.includes('/invitations') ? 'invitation'
        : url.endsWith('-selection') ? 'quota' : url.includes('/subscription/') ? 'subscription' : 'saved')
    },
    onError: (error: Error) => feedbackError(error),
    onSettled: () => Promise.all([
      client.invalidateQueries({ queryKey: orgKey(scope) }),
      client.invalidateQueries({ queryKey: ['private', 'inbox', scope.user] }),
    ]),
  })
}

export function utcWindow(days: number) {
  const end = new Date()
  end.setUTCDate(end.getUTCDate() + 1)
  const start = new Date(end)
  start.setUTCDate(start.getUTCDate() - days)
  return { start: start.toISOString().slice(0, 10), end: end.toISOString().slice(0, 10) }
}

export function download(data: Blob, filename: string) {
  const url = URL.createObjectURL(data)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

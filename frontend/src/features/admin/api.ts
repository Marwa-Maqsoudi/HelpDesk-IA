import { useQuery } from '@tanstack/react-query'
import { useOutletContext } from 'react-router-dom'
import { api } from '@/services/api/client'
import { bearer } from '@/services/api/auth'
import { expireIfCurrent, sessionSignal } from '@/stores/authStore'

export type PlatformScope = { token: string; user: number }
export type Params = Record<string, string | number | boolean | undefined>
export type Cursor<T> = { items: T[]; next_cursor: string | number | null }
export type Row = { id: number } & Record<string, unknown>
export type Stats = {
  organizations: Record<string, number>; users: Record<string, number>; plans: Record<string, number>;
  subscriptions: Record<string, number>; organization_requests: Record<string, number>; simulated_payments: Record<string, number>;
  successful_simulated_amount_mad: string; tickets: { total: number; by_status: Record<string, number>; by_urgency: Record<string, number> };
  timeline: Array<{day: string; organizations_created: number; requests_received: number; tickets_received: number; simulated_transactions: number}>;
}
export type Monitoring = { generated_at: string; stale: boolean; components: {key: string; state: string; checked_at: string; code: string; latency_ms?: number}[] }
export const platformKey = (scope: PlatformScope) => ['private', 'platform', scope.user] as const
export const usePlatform = () => useOutletContext<PlatformScope>()

export async function platformRequest<T>(scope: PlatformScope, url: string, filter?: Params,
  options: { method?: string; data?: unknown; signal?: AbortSignal; file?: boolean } = {}) {
  try {
    return (await api.request<T>({ ...bearer(scope.token, sessionSignal(options.signal ?? new AbortController().signal)),
      method: options.method ?? 'GET', url, params: filter, data: options.data, responseType: options.file ? 'blob' : 'json' })).data
  } catch (error) {
    expireIfCurrent(error, scope.token)
    throw error
  }
}

export function usePlatformRead<T>(url: string, filter?: Params, interval?: number, enabled = true) {
  const scope = usePlatform()
  return useQuery({ queryKey: [...platformKey(scope), url, filter],
    queryFn: ({ signal }) => platformRequest<T>(scope, url, filter, { signal }), refetchInterval: interval, enabled, retry: false })
}

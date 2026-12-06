import { api } from './client'
import { ApiError } from './errors'

type HealthResponse = { status: 'ok' }

export const healthQueryKey = ['health', 'public'] as const

export async function checkHealth(signal?: AbortSignal): Promise<HealthResponse> {
  const { data } = await api.get<unknown>('/health', { signal })
  if (typeof data !== 'object' || data === null || !('status' in data) || data.status !== 'ok') {
    throw new ApiError('unexpected')
  }
  return { status: 'ok' }
}

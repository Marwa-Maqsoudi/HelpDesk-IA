import { planCatalogSchema } from '@/types/plan'
import { api } from './client'
import { ApiError } from './errors'

export const plansQueryKey = ['plans', 'public'] as const

export async function getPlans(signal: AbortSignal) {
  const { data } = await api.get<unknown>('/plans', { signal })
  const parsed = planCatalogSchema.safeParse(data)
  if (!parsed.success) throw new ApiError('unexpected')
  return parsed.data.sort((a, b) => a.code.localeCompare(b.code, 'en'))
}

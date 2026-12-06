import { z } from 'zod'
import { api } from './client'
import { ApiError } from './errors'

const id = z.number().int().positive()
const roles = z.enum(['owner', 'admin', 'member'])
const organization = z.object({ id, name: z.string(), is_active: z.boolean() })
const membership = z.object({ organization_id: id, user_id: id, role: roles, is_active: z.boolean(), quota_suspended: z.boolean() })
const profile = z.object({ id, email: z.string(), full_name: z.string(), is_active: z.boolean() })
const credentials = z.object({ access_token: z.string(), token_type: z.literal('bearer') })

export type Role = z.infer<typeof roles>
export type Workspace = { id: number; name: string; role: Role }
export type Profile = z.infer<typeof profile>
export type Session = { token: string; expiresAt: number; profile: Profile; platform: boolean; workspaces: Workspace[] }

export function bearer(token: string, signal?: AbortSignal) {
  return { headers: { Authorization: `Bearer ${token}` }, signal }
}

function parse<T>(schema: z.ZodType<T>, data: unknown): T {
  const result = schema.safeParse(data)
  if (!result.success) throw new ApiError('unexpected')
  return result.data
}

export async function authenticate(email: string, password: string, signal: AbortSignal): Promise<Session> {
  const { data } = await api.post<unknown>('/auth/login', new URLSearchParams({ username: email, password }), { signal })
  const { access_token: token } = parse(credentials, data)
  let claims: { sub: string; exp: number }
  try {
    claims = z.object({ sub: z.string().regex(/^\d+$/), exp: z.number().int().positive() })
      .parse(JSON.parse(atob(token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/'))))
  } catch {
    throw new ApiError('unexpected')
  }
  const userId = Number(claims.sub)
  if (!Number.isSafeInteger(userId) || userId < 1) throw new ApiError('unexpected')
  const config = bearer(token, signal)
  const user = parse(profile, (await api.get<unknown>(`/users/${userId}`, config)).data)
  if (user.id !== userId || !user.is_active) throw new ApiError('unauthenticated')
  let platform = false
  try {
    await api.get('/admin/memberships', { ...config, params: { user_id: userId, limit: 1 } })
    platform = true
  } catch (error) {
    if (!(error instanceof ApiError && error.status === 403)) throw error
  }
  const workspaces: Workspace[] = []
  if (!platform) {
    for (let skip = 0; ; skip += 100) {
      const list = parse(z.array(organization), (await api.get<unknown>('/organizations/', { ...config, params: { skip, limit: 100 } })).data)
      for (const org of list) {
        if (!org.is_active) continue
        try {
          const member = await getMembership(token, org.id, userId, signal)
          workspaces.push({ id: org.id, name: org.name, role: member.role })
        } catch (error) {
          if (!(error instanceof ApiError && [403, 404].includes(error.status ?? 0))) throw error
        }
      }
      if (list.length < 100) break
    }
  }
  return { token, expiresAt: claims.exp * 1000, profile: user, platform, workspaces }
}

export async function getMembership(token: string, organizationId: number, userId: number, signal: AbortSignal) {
  const { data } = await api.get<unknown>(`/organizations/${organizationId}/members/${userId}`, bearer(token, signal))
  const member = parse(membership, data)
  if (member.organization_id !== organizationId || member.user_id !== userId || !member.is_active || member.quota_suspended) {
    throw new ApiError('forbidden', 403)
  }
  return member
}

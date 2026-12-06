import { z } from 'zod'
import { api } from './client'
import { ApiError } from './errors'

const organizationSchema = z.object({ name: z.string(), slug: z.string().min(1), organization_type: z.string(), public_description: z.string().nullable(), logo_url: z.string().nullable() })
const run = z.object({ text: z.string(), marks: z.array(z.enum(['bold', 'italic', 'underline'])), href: z.string().nullish() })
const block = z.object({ kind: z.enum(['paragraph', 'ordered_item', 'unordered_item']), runs: z.array(run) })
const ticketSchema = z.object({
  reference: z.string(), organization: organizationSchema, status: z.enum(['received', 'in_progress', 'closed']),
  created_at: z.iso.datetime({ offset: true }), events: z.array(z.object({ type: z.enum(['created', 'started', 'published', 'reopened', 'closed']), at: z.iso.datetime({ offset: true }) })),
  published_response: z.string().nullish(), published_content: z.array(block).nullish(),
})
export type PublicOrganization = z.infer<typeof organizationSchema>
export type PublicTicket = z.infer<typeof ticketSchema>
export type Deposit = { email: string; subject: string; description: string; name?: string; locale: 'en' | 'fr' }

function parse<T>(schema: z.ZodType<T>, data: unknown): T {
  const result = schema.safeParse(data)
  if (!result.success) throw new ApiError('unexpected')
  return result.data
}
const tokenSchema = z.string().regex(/^[A-Za-z0-9_-]{43}$/)
const referenceSchema = z.string().regex(/^[0-9a-f]{32}$/i)
const ack = z.object({ message: z.string() })

export async function listSupportOrganizations(q: string, cursor: string | null, signal: AbortSignal) {
  const { data } = await api.get<unknown>('/public/organizations', { params: { q: q || undefined, cursor: cursor ?? undefined, limit: 12 }, signal })
  return parse(z.object({ items: z.array(organizationSchema), next_cursor: z.string().nullable() }), data)
}
export async function getSupportOrganization(slug: string, signal: AbortSignal) {
  return parse(organizationSchema, (await api.get<unknown>(`/public/organizations/${encodeURIComponent(slug)}`, { signal })).data)
}
export async function depositSupportTicket(slug: string, payload: Deposit, signal: AbortSignal) {
  return parse(ack, (await api.post<unknown>(`/public/organizations/${encodeURIComponent(slug)}/tickets`, payload, { signal })).data)
}
export async function confirmSupportTicket(token: string, signal: AbortSignal) {
  return parse(z.object({ reference: referenceSchema }), (await api.post<unknown>('/public/ticket-confirmations', { token }, { signal })).data)
}
export async function exchangeSupportLink(token: string, signal: AbortSignal) {
  return parse(z.object({ access_token: tokenSchema, expires_in: z.number().int().min(1).max(900) }),
    (await api.post<unknown>('/public/ticket-tracking/exchange', { token }, { signal })).data)
}
export async function getTrackedTicket(session: string, signal: AbortSignal) {
  return parse(ticketSchema, (await api.get<unknown>('/public/ticket-tracking/current', {
    headers: { 'Tracking-Session': session, 'Cache-Control': 'no-store' }, signal,
  })).data)
}
export async function recoverSupportLink(email: string, reference: string, signal: AbortSignal) {
  return parse(ack, (await api.post<unknown>('/public/ticket-tracking/recovery', { email, reference }, { signal })).data)
}
export function supportLogo(path: string | null) {
  return path && /^\/public\/logos\/[a-f0-9]{32}$/.test(path)
    ? (api.defaults.baseURL ?? '/api').replace(/\/$/, '') + path : null
}

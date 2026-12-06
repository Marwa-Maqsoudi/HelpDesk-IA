import { api } from '@/services/api/client'
import { bearer } from '@/services/api/auth'
import { expireIfCurrent, sessionSignal } from '@/stores/authStore'
import type { TicketStatus, TicketUrgency } from '@/types/ticket'

export type Ticket = {
  id: number; business_version: number; subject: string; description: string; status: TicketStatus
  category: string | null; intent: string | null; urgency: TicketUrgency | null; language: string | null
  channel: string; requester_name: string; requester_email: string; created_at: string; updated_at: string
  classification_status: string | null
  classification_details?: { model_version?: string; confidence?: Partial<Record<'category' | 'intent', { type: string; value: number }>> } | null
  classified_at: string | null; final_response: string | null
}
export type Counts = { total: number; by_status: Record<string, number>; by_urgency: Record<string, number> }
export type Activity = { ticket_id: number; kind: string; at: string }
export type Statistics = {
  plan: 'free' | 'pro'; operational_tickets: Counts; tickets: Counts; recent_activity: Activity[]
  advanced: { timeline: { day: string; received: number; resolved: number }[]; ai: { accepted: number; corrected: number; rejected: number; reviewed: number }; resolution: { average_seconds: number | null; samples: number } } | null
}
export type Passage = { chunk_id: number; document_name: string; page_number: number | null; section_title: string | null; rank: number }
export type Retrieval = Passage & { document_id: number; content: string; score: number }
export type Mark = 'bold' | 'italic' | 'underline'
export type Block = { kind: 'paragraph' | 'ordered_item' | 'unordered_item'; runs: { text: string; marks: Mark[]; href?: string | null }[] }
export type Answer = {
  id: number; origin: 'ai' | 'manual'; generated_text: string | null; review_status: string; generation_status: string
  validated_at: string | null; obsolete_at: string | null; created_at: string; content: Block[] | null; model_name: string | null
  sources: (Passage & { source_excerpt: string; retrieval_score: number })[]
}
export type Review = { id: number; decision: string; corrected_text: string | null; comment: string | null; created_at: string }
export type Processing = { state: string; stage?: string; result?: string; attempts?: number; due_at?: string | null }
export type Event = { id: number; kind: string; at: string }
export type CursorPage<T> = { items: T[]; next_cursor: number | null }
export type Notice = { id: number; kind: string; ticket_id: number | null; created_at: string; read_at: string | null }
export type Notices = CursorPage<Notice> & { unread_count: number }
export type Document = { id: number; filename: string; file_type: 'pdf' | 'md'; file_size: number; status: string; quota_suspended: boolean; updated_at: string }
export type Scope = { token: string; org: number; user: number }
type Params = Record<string, string | number | boolean | undefined>

export function agentKey(scope: Scope) {
  return ['private', 'agent', scope.org, scope.user] as const
}

export async function agentRequest<T>(scope: Scope, method: 'GET' | 'PUT' | 'PATCH' | 'POST', url: string,
  { params, data, signal }: { params?: Params; data?: unknown; signal?: AbortSignal } = {}) {
  try {
    const config = bearer(scope.token, sessionSignal(signal ?? new AbortController().signal))
    return (await api.request<T>({
      ...config, method, url, params: { organization_id: scope.org, ...params }, data,
    })).data
  } catch (error) {
    expireIfCurrent(error, scope.token)
    throw error
  }
}


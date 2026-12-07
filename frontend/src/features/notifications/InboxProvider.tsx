import { useQueries } from '@tanstack/react-query'
import { useEffect, useRef, type ReactNode } from 'react'
import { noticeSound } from './feedback'
import { audiences, inboxPage, InboxContext, type InboxScope } from './inbox'

export function InboxProvider({ scope, children }: { scope: InboxScope; children: ReactNode }) {
  const results = useQueries({ queries: audiences(scope).map((audience) => ({
    ...inboxPage(scope, audience), refetchInterval: 8_000, refetchIntervalInBackground: false,
  })) })
  const count = results.every((result) => result.data && !result.isError)
    ? results.reduce((sum, result) => sum + (result.data?.unread_count ?? 0), 0) : undefined
  const recent = results.flatMap((result) => result.data?.items ?? []).sort((a, b) => b.id - a.id).slice(0, 5)
  const newest = recent[0]?.id ?? 0
  const baseline = useRef<number | undefined>(undefined)
  useEffect(() => {
    if (count === undefined) return
    if (baseline.current !== undefined && recent.some((row) => row.id > baseline.current! && !row.read_at)) noticeSound()
    baseline.current = Math.max(baseline.current ?? 0, newest)
  }, [count, newest, recent])
  return <InboxContext.Provider value={{ scope, count, recent, pending: results.some((result) => result.isPending),
    error: results.some((result) => result.isError) }}>{children}</InboxContext.Provider>
}

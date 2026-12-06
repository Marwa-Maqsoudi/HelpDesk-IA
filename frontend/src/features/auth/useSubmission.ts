import { useEffect, useRef, useState } from 'react'
import { normalizeApiError, type ApiError } from '@/services/api/errors'

export function useSubmission() {
  const active = useRef<AbortController | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => () => { active.current?.abort(); active.current = null }, [])

  async function run(work: (signal: AbortSignal) => Promise<void>) {
    if (active.current) return
    const controller = new AbortController()
    active.current = controller
    setError(null)
    setBusy(true)
    try {
      await work(controller.signal)
    } catch (failure) {
      if (!controller.signal.aborted) setError(normalizeApiError(failure))
    } finally {
      if (active.current === controller) {
        active.current = null
        setBusy(false)
      }
    }
  }

  return { run, error, busy }
}

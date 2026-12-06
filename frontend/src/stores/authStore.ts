import { create } from 'zustand'
import type { Session, Workspace } from '@/services/api/auth'
import { queryClient } from '@/services/queryClient'
import { ApiError } from '@/services/api/errors'

type AuthState = {
  session: Session | null
  workspace: Workspace | null
  expired: boolean
  signedOut: boolean
  start: (session: Session) => void
  select: (workspace: Workspace | null) => void
  clear: (expired?: boolean, signedOut?: boolean) => void
}

let timer: ReturnType<typeof setTimeout> | undefined
let scope = new AbortController()

function resetPrivateScope() {
  scope.abort()
  scope = new AbortController()
  void queryClient.cancelQueries({ queryKey: ['private'] })
  queryClient.removeQueries({ queryKey: ['private'] })
}

export const useAuthStore = create<AuthState>((set, get) => ({
  session: null, workspace: null, expired: false, signedOut: false,
  start(session) {
    if (session.expiresAt <= Date.now()) throw new ApiError('unauthenticated', 401)
    resetPrivateScope()
    clearTimeout(timer)
    set({ session, workspace: session.workspaces.length === 1 ? session.workspaces[0] : null, expired: false, signedOut: false })
    timer = setTimeout(() => get().clear(true), Math.min(session.expiresAt - Date.now(), 2_147_483_647))
  },
  select(workspace) {
    const existing = get().session
    if (workspace && !existing?.workspaces.some(({ id }) => id === workspace.id)) return
    resetPrivateScope()
    set({ workspace })
  },
  clear(expired = false, signedOut = false) {
    clearTimeout(timer)
    resetPrivateScope()
    set({ session: null, workspace: null, expired, signedOut })
  },
}))

export function sessionSignal(signal: AbortSignal) {
  return AbortSignal.any([signal, scope.signal])
}

export function expireIfCurrent(error: unknown, token: string) {
  const store = useAuthStore.getState()
  if (error instanceof ApiError && error.status === 401 && store.session?.token === token) store.clear(true)
}

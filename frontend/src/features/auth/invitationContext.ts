let invitation: string | null = null

if (typeof window !== 'undefined' && window.location.pathname.endsWith('/accept-invitation')) {
  const url = new URL(window.location.href)
  const value = url.searchParams.get('token')
  invitation = value && value.length <= 512 ? value : null
  if (url.searchParams.has('token')) {
    url.searchParams.delete('token')
    window.history.replaceState(window.history.state, '', url.pathname + url.search + url.hash)
  }
}

export function invitationToken() { return invitation }
export function clearInvitation() { invitation = null }

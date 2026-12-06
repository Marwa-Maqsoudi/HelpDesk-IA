let credential: { kind: 'confirm' | 'track'; token: string } | null = null

export function readSupportFragment() {
  if (typeof window === 'undefined') return
  const url = new URL(window.location.href)
  const kind = url.pathname.endsWith('/support/confirm') ? 'confirm' : url.pathname.endsWith('/support/track') ? 'track' : null
  if (kind && url.hash) {
    credential = null
    const token = new URLSearchParams(url.hash.slice(1)).get('token')
    if (token && /^[A-Za-z0-9_-]{43}$/.test(token)) credential = { kind, token }
    window.history.replaceState(window.history.state, '', url.pathname + url.search)
  }
}

readSupportFragment()

export function takeSupportToken(kind: 'confirm' | 'track') {
  return credential?.kind === kind ? credential.token : null
}
export function clearSupportToken() { credential = null }
export function organizationPath(slug: string) { return '/support/organizations/' + encodeURIComponent(slug) }

import { UserRound } from 'lucide-react'

export function ProfileIdentity({ name, role, email, compact = false, initials = true }: {
  name: string
  role?: string
  email?: string
  compact?: boolean
  initials?: boolean
}) {
  const letters = initials && (name.match(/[\p{L}\p{N}][\p{L}\p{M}\p{N}]*/gu) ?? []).slice(0, 2)
    .map((word) => word.match(/^.[\p{M}]*/u)?.[0]).join('').toLocaleUpperCase()

  return <span className="flex min-w-0 flex-1 items-center gap-2 text-start">
    <span className="workspace-avatar" aria-hidden="true">{letters || <UserRound size={17} />}</span>
    {!compact && <span className="workspace-profile-name" title={name}><strong>{name}</strong>{role && <small>{role}</small>}{email && <small title={email}>{email}</small>}</span>}
  </span>
}

import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { ProfileIdentity } from '@/components/common/ProfileIdentity'
import { Badge } from '@/components/ui/badge'
import { Empty, Pager, Panel, QueryError } from '@/features/agent/shared'
import { LoadingSpinner } from '@/components/common/LoadingSpinner'
import { useMemberProfiles, useRead, useWrite, type MemberProfile, type Usage } from '@/features/organization/api'
import { useBilling } from './billing'

const categories = ['admins', 'agents', 'documents'] as const
type Category = typeof categories[number]
type Item = { id: number; user_id: number | null; filename: string | null; suspended: boolean }
type Compliance = Record<Category, Item[]> & { usage: Usage }

export function CompliancePanel() {
  const { t, base } = useBilling()
  const query = useRead<Compliance>(base + '/compliance')
  const profiles = useMemberProfiles(Boolean(query.data?.admins.length || query.data?.agents.length))
  if (query.error) return <QueryError error={query.error} retry={query.refetch} />
  if (!query.data) return <LoadingSpinner />
  const data = query.data
  const flagged = categories.filter((key) => data.usage.required_actions.includes(key) || data.usage[key].suspended > 0)
  if (!flagged.length) return null
  return <Panel title={t('compliance')}>
    <p className="billing-caption">{t('complianceIntro')}</p>
    {profiles.error && <QueryError error={profiles.error} retry={profiles.refetch} />}
    <div className="billing-compliance">
      {flagged.map((category) => {
        const items = data[category]
        const limit = data.usage[category].limit
        const version = items.map((item) => `${item.id}:${item.suspended}`).join(',')
        return <Selection key={category + ':' + limit + ':' + version} category={category} limit={limit} items={items} profiles={profiles.data ?? []} />
      })}
    </div>
  </Panel>
}

function Selection({ category, limit, items, profiles }: { category: Category; limit: number; items: Item[]; profiles: MemberProfile[] }) {
  const { t, base } = useBilling()
  const [selected, setSelected] = useState(() => new Set(items.filter((item) => !item.suspended).map((item) => item.id)))
  const [page, setPage] = useState(1)
  const save = useWrite()
  const documents = category === 'documents'
  const path = documents ? '/document-selection' : '/member-selection'
  const field = documents ? 'document_ids' : category === 'admins' ? 'admin_ids' : 'agent_ids'
  const people = new Map(profiles.map((member) => [member.user_id, member]))
  return <form className="billing-selection" onSubmit={(event) => {
    event.preventDefault()
    if (save.isPending || selected.size > limit) return
    save.mutate({ url: base + path, method: 'PUT', data: { [field]: [...selected] } })
  }}>
    <h3>{t(category)}</h3>
    <p aria-live="polite">{t('selected', { selected: selected.size, limit })}</p>
    {!items.length && <Empty />}
    <ul>{items.slice((page - 1) * 10, page * 10).map((item) => {
      const person = item.user_id === null ? undefined : people.get(item.user_id)
      const checked = selected.has(item.id)
      return <li key={item.id}><label>
        <input type="checkbox" checked={checked} disabled={save.isPending || (!checked && selected.size >= limit)} onChange={(event) => {
          const next = new Set(selected)
          if (event.target.checked) next.add(item.id)
          else next.delete(item.id)
          setSelected(next)
        }} />
        {person ? <ProfileIdentity name={person.full_name} email={person.email} /> : <span>{item.filename ?? t('identityUnavailable')}</span>}
        <Badge tone={item.suspended ? 'warning' : 'success'}>{t(item.suspended ? 'suspended' : 'operational')}</Badge>
      </label></li>
    })}</ul>
    <Pager page={page} count={Math.min(10, items.length - (page - 1) * 10)} total={items.length} onPage={setPage}
      previous={page > 1 ? () => setPage(page - 1) : undefined} next={page * 10 < items.length ? () => setPage(page + 1) : undefined} />
    {save.error && <QueryError error={save.error} />}
    {save.isSuccess && <p role="status">{t('selectionSaved')}</p>}
    <Button type="submit" disabled={save.isPending || selected.size > limit || items.length === 0}>{t('saveSelection')}</Button>
  </form>
}

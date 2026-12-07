import { PageHeader } from '@/components/common/PageHeader'
import { ProfileIdentity } from '@/components/common/ProfileIdentity'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Crown, Ellipsis, Headset, MailPlus, RotateCcw, Search, ShieldCheck, UserMinus, UserPlus, Users } from 'lucide-react'
import { Dialog, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from '@/components/ui/dialog'
import { Button } from '@/components/ui/button'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Input } from '@/components/ui/input'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Metric } from './Metric'
import { useSearchParams } from 'react-router-dom'
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from '@/components/ui/dropdown-menu'
import { Badge } from '@/components/ui/badge'
import { LoadingSpinner } from '@/components/common/LoadingSpinner'
import { Empty, Pager, Panel, QueryError } from '@/features/agent/shared'
import { useDate } from '@/features/agent/hooks'
import { orgPath, useMemberProfiles, useOrganization, useRead, useWrite, type Invitation, type Stats } from './api'
import { Workload } from './Analytics'

export function Team() {
  const { t } = useTranslation('organization')
  const scope = useOrganization()
  const [params, setParams] = useSearchParams()
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(0)
  const [role, setRole] = useState('')
  const [addOpen, setAddOpen] = useState(false)
  const [memberStatus, setMemberStatus] = useState('')
  const base = orgPath(scope.org)
  const members = useMemberProfiles()
  const stats = useRead<Stats>(base + '/statistics')
  const write = useWrite()
  const date = useDate()
  const query = search.trim().toLocaleLowerCase()
  const filtered = (members.data ?? []).filter((member) => {
    const status = !member.is_active ? 'inactive' : member.quota_suspended ? 'suspended' : 'active'
    return (!role || member.role === role) && (!memberStatus || memberStatus === status) &&
      (!query || member.full_name.toLocaleLowerCase().includes(query) || member.email.toLocaleLowerCase().includes(query))
  })
  const currentPage = Math.min(page, Math.max(0, Math.ceil(filtered.length / 10) - 1))
  const pageItems = filtered.slice(currentPage * 10, (currentPage + 1) * 10)
  return <>
    <PageHeader variant="workspace" title={t('team')} description={t('teamIntro')} />
    {members.data && <div className="org-metrics">
      <Metric label={t('totalMembers')} value={members.data.length} icon={Users} tone="blue" />
      <Metric label={t('owner')} value={members.data.filter((member) => member.role === 'owner').length} icon={Crown} tone="gold" />
      <Metric label={t('admins')} value={members.data.filter((member) => member.role === 'admin').length} icon={ShieldCheck} tone="purple" />
      <Metric label={t('agents')} value={members.data.filter((member) => member.role === 'member').length} icon={Headset} tone="green" />
    </div>}
    <Tabs value={params.get('tab') === 'workload' ? 'workload' : params.get('tab') === 'invitations' && scope.role === 'owner' ? 'invitations' : 'members'}
      onValueChange={(tab) => setParams(tab === 'members' ? {} : { tab }, { replace: true })}>
      <TabsList aria-label={t('team')}><TabsTrigger value="members">{t('members')}</TabsTrigger>
        {scope.role === 'owner' && <TabsTrigger value="invitations">{t('invitations')}</TabsTrigger>}
        <TabsTrigger value="workload">{t('workload')}</TabsTrigger>
      </TabsList>
      <TabsContent value="members" className="org-stack">
        <Dialog open={addOpen} onOpenChange={setAddOpen}>
          <DialogTrigger asChild><Button className="justify-self-start"><UserPlus />{t('addMember')}</Button></DialogTrigger>
          <DialogContent><DialogTitle>{t('addMember')}</DialogTitle><DialogDescription>{t('exactEmailHelp')}</DialogDescription>
          <form className="org-filters org-invite-form" onSubmit={(event) => {
            event.preventDefault()
            const data = new FormData(event.currentTarget)
            const email = String(data.get('email') ?? '').trim()
            if (email) write.mutate({ url: base + '/members/by-email', data: { email, role: data.get('role') ?? 'member' } }, { onSuccess: () => setAddOpen(false) })
          }}>
            <label>{t('email')}<Input name="email" type="email" maxLength={255} required /></label>
            {scope.role === 'owner' && <label>{t('role')}<select name="role"><option value="member">{t('member')}</option><option value="admin">{t('admin')}</option></select></label>}
            <Button type="submit" disabled={write.isPending}>{t('addMember')}</Button>
          </form>
          {write.error && <QueryError error={write.error} />}
          </DialogContent>
        </Dialog>
        <Panel title={t('members')} action={<div className="org-actions org-member-filters"><label>{t('searchMembers')}<span className="org-search-input"><Search size={15} /><Input type="search" value={search} onChange={(event) => { setSearch(event.target.value); setPage(0) }} /></span></label><label>{t('role')} <select value={role} onChange={(event) => { setRole(event.target.value); setPage(0) }}>
          <option value="">{t('all')}</option>{(['owner', 'admin', 'member'] as const).map((value) => <option value={value} key={value}>{t(value)}</option>)}
        </select></label><label>{t('status')} <select value={memberStatus} onChange={(event) => { setMemberStatus(event.target.value); setPage(0) }}>
          <option value="">{t('all')}</option><option value="active">{t('activeMembership')}</option><option value="suspended">{t('suspended')}</option><option value="inactive">{t('inactiveMembership')}</option>
        </select></label></div>}>
          {write.error && <QueryError error={write.error} />}{write.isSuccess && <p role="status">{t('saved')}</p>}
          {members.error && <QueryError error={members.error} retry={members.refetch} />}{members.isPending && <LoadingSpinner />}
          {members.data && pageItems.length === 0 && <Empty />}
          {pageItems.length > 0 && <Table className="org-data-table org-members-table"><TableHeader><TableRow>
            {(['memberColumn', 'role', 'joined', 'status', 'actions'] as const).map((key) => <TableHead key={key} scope="col">{t(key)}</TableHead>)}
          </TableRow></TableHeader><TableBody>{pageItems.map((member) => <TableRow key={member.id}>
            <TableCell><ProfileIdentity name={member.full_name} email={member.email} /></TableCell>
            <TableCell><Badge className="org-semantic-badge" data-tone={member.role === 'owner' ? 'gold' : member.role === 'admin' ? 'purple' : 'blue'}>{t(member.role)}</Badge></TableCell><TableCell>{date(member.joined_at)}</TableCell>
            <TableCell><Badge className="org-semantic-badge" data-tone={!member.is_active ? 'slate' : member.quota_suspended ? 'gold' : 'green'}>
              {t(!member.is_active ? 'inactiveMembership' : member.quota_suspended ? 'suspended' : 'activeMembership')}
            </Badge></TableCell>
            <TableCell>{member.role !== 'owner' && member.user_id !== scope.user && (scope.role === 'owner' || member.role === 'member') && (member.is_active || member.can_reactivate) &&
              <DropdownMenu><DropdownMenuTrigger asChild><Button variant="ghost" aria-label={t('memberActions', { name: member.full_name })} disabled={write.isPending}><Ellipsis /></Button></DropdownMenuTrigger>
                <DropdownMenuContent align="end">
                  {member.is_active && scope.role === 'owner' && <DropdownMenuItem onSelect={() => {
                    if (window.confirm(t('confirmRole'))) write.mutate({ url: base + '/members/' + member.user_id + '/role',
                      method: 'PATCH', data: { role: member.role === 'admin' ? 'member' : 'admin' } })
                  }}><ShieldCheck size={16} />{t(member.role === 'admin' ? 'makeAgent' : 'makeAdmin')}</DropdownMenuItem>}
                  {member.is_active ? <DropdownMenuItem onSelect={() => {
                    if (window.confirm(t('confirmDeactivate'))) write.mutate({ url: base + '/members/' + member.user_id + '/deactivate', method: 'PATCH' })
                  }}><UserMinus size={16} />{t('deactivate')}</DropdownMenuItem>
                    : <DropdownMenuItem onSelect={() => {
                      if (window.confirm(t('confirmReactivate'))) write.mutate({ url: base + '/members/', data: { user_id: member.user_id, role: member.role } })
                    }}><UserPlus size={16} />{t('reactivate')}</DropdownMenuItem>}
                </DropdownMenuContent>
              </DropdownMenu>}
          </TableCell></TableRow>)}</TableBody></Table>}
          <Pager page={currentPage + 1} count={pageItems.length} total={filtered.length} onPage={(selected) => setPage(selected - 1)}
            previous={currentPage ? () => setPage(currentPage - 1) : undefined}
            next={filtered.length > (currentPage + 1) * 10 ? () => setPage(currentPage + 1) : undefined} />
        </Panel>
      </TabsContent>
      {scope.role === 'owner' && <TabsContent value="invitations"><Invitations /></TabsContent>}
      <TabsContent value="workload">{stats.error ? <QueryError error={stats.error} retry={stats.refetch} /> : stats.data ? <Workload stats={stats.data} /> : <LoadingSpinner />}</TabsContent>
    </Tabs>
  </>
}

function Invitations() {
  const { t } = useTranslation('organization')
  const scope = useOrganization()
  const date = useDate()
  const [page, setPage] = useState(0)
  const path = orgPath(scope.org) + '/invitations'
  const query = useRead<Invitation[]>(path)
  const write = useWrite()
  const total = query.data?.length ?? 0
  const currentPage = Math.min(page, Math.max(0, Math.ceil(total / 10) - 1))
  const items = query.data?.slice(currentPage * 10, (currentPage + 1) * 10) ?? []
  return <div className="org-stack"><Panel title={t('invite')} icon={<MailPlus />}>
    <form className="org-filters org-invite-form" onSubmit={(event) => {
      event.preventDefault()
      const form = event.currentTarget
      const data = new FormData(form)
      write.mutate({ url: path, data: { email: data.get('email'), role: data.get('role') } }, { onSuccess: () => form.reset() })
    }}>
      <label>{t('email')}<Input type="email" name="email" maxLength={255} required /></label>
      <label>{t('role')}<select name="role"><option value="member">{t('member')}</option><option value="admin">{t('admin')}</option></select></label>
      <Button type="submit" disabled={write.isPending}>{t('invite')}</Button>
    </form>
    {write.error && <QueryError error={write.error} />}{write.isSuccess && <p role="status">{t('saved')}</p>}
  </Panel><Panel title={t('invitations')}>
    {query.error && <QueryError error={query.error} retry={query.refetch} />}{query.isPending && <LoadingSpinner />}
    {query.data && items.length === 0 && <Empty />}
    <ul className="org-list">{items.map((item) => <li key={item.id}><div><strong>{item.email}</strong>
      <p>{t(item.role)} · {t('expiresOn', { date: date(item.expires_at) })}</p>
      <Badge className="org-semantic-badge" data-tone={item.status === 'accepted' ? 'green' : item.status === 'pending' ? 'blue' : item.status === 'revoked' ? 'red' : 'slate'}>
        {t(`invitationStatus.${item.status}`, { defaultValue: item.status })}
      </Badge></div><div className="org-actions">
      {['pending', 'expired'].includes(item.status) && <Button variant="outline" disabled={write.isPending}
        onClick={() => write.mutate({ url: path + '/' + item.id + '/resend' })}><RotateCcw />{t('resend')}</Button>}
      {item.status === 'pending' && <Button variant="ghost" disabled={write.isPending} onClick={() => {
        if (window.confirm(t('confirmRevoke'))) write.mutate({ url: path + '/' + item.id + '/revoke', method: 'PATCH' })
      }}>{t('revoke')}</Button>}
    </div></li>)}</ul>
    <Pager page={currentPage + 1} count={items.length} total={total} onPage={(selected) => setPage(selected - 1)}
      previous={currentPage ? () => setPage(currentPage - 1) : undefined}
      next={total > (currentPage + 1) * 10 ? () => setPage(currentPage + 1) : undefined} />
  </Panel></div>
}

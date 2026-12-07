import { Badge } from '@/components/ui/badge'
import { FilePicker } from './FilePicker'
import { ProfileIdentity } from '@/components/common/ProfileIdentity'
import { useEffect, useMemo, useState } from 'react'
import { Building2, Copy, Download, ExternalLink, ShieldCheck } from 'lucide-react'
import qrcode from 'qrcode-generator'
import { useTranslation } from 'react-i18next'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Dialog, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from '@/components/ui/dialog'
import { LoadingSpinner } from '@/components/common/LoadingSpinner'
import { Panel, QueryError } from '@/features/agent/shared'
import { useAuthStore } from '@/stores/authStore'
import { supportLogo } from '@/services/api/support'
import { QuotaCards } from './Analytics'
import { download, orgPath, useMemberProfiles, useOrganization, useRead, useWrite, type Org, type Subscription, type Usage } from './api'

function validLogo(file: File) {
  return file.size > 0 && file.size <= 2 * 1024 * 1024 && ['image/png', 'image/jpeg', 'image/webp'].includes(file.type)
}

export function OrganizationProfile() {
  const { t } = useTranslation('organization')
  const scope = useOrganization()
  const path = orgPath(scope.org)
  const org = useRead<Org>(path)
  const plan = useRead<Subscription>(path + '/subscription')
  const usage = useRead<Usage>(path + '/subscription/usage')
  const members = useMemberProfiles()
  const write = useWrite()
  const [preview, setPreview] = useState<File>()
  const [previewUrl, setPreviewUrl] = useState<string>()
  const owner = members.data?.find((member) => member.role === 'owner')
  const eligible = members.data?.filter((member) => member.role !== 'owner' && member.is_active && member.account_active && !member.quota_suspended) ?? []
  const [transferOpen, setTransferOpen] = useState(false)
  useEffect(() => {
    if (!preview || !validLogo(preview)) return
    const url = URL.createObjectURL(preview)
    queueMicrotask(() => setPreviewUrl(url))
    return () => URL.revokeObjectURL(url)
  }, [preview])
  if (org.error) return <QueryError error={org.error} retry={org.refetch} />
  if (!org.data) return <LoadingSpinner />
  const current = org.data
  const logo = supportLogo(current.logo_url)
  const portalPath = import.meta.env.BASE_URL.replace(/\/$/, '') + '/support/organizations/' + encodeURIComponent(current.slug)
  return <>
    <header className="org-hero"><div className="org-identity">
      {logo ? <img className="org-mark" src={logo} alt="" referrerPolicy="no-referrer" /> : <span className="org-identity-mark"><Building2 aria-hidden="true" /></span>}
      <div><h1>{current.name}</h1><p>{current.organization_type}</p><div className="org-actions">
        <Badge tone={current.is_active ? 'success' : 'neutral'}>{t(current.is_active ? 'active' : 'inactive')}</Badge>
        {plan.data && <Badge tone="info">{plan.data.plan.name}</Badge>}
      </div></div>
    </div></header>
    {write.error && <QueryError error={write.error} />}{write.isSuccess && <p role="status">{t('saved')}</p>}
    <Panel title={t('general')}>
        {scope.role === 'owner' ? <>
          <form className="org-form org-profile-form" key={JSON.stringify(current)} onSubmit={(event) => {
            event.preventDefault()
            write.mutate({ url: path, method: 'PATCH', data: Object.fromEntries(new FormData(event.currentTarget)) })
          }}>
            <label>{t('name')}<Input name="name" defaultValue={current.name} minLength={2} maxLength={150} required /></label>
            <label>{t('email')}<Input type="email" name="email" defaultValue={current.email} required /></label>
            <label>{t('organizationType')}<Input name="organization_type" defaultValue={current.organization_type} maxLength={100} /></label>
            <label>{t('slug')}<Input value={current.slug} readOnly /></label>
            <label>{t('description')}<Textarea name="description" defaultValue={current.description} minLength={10} maxLength={2000} required /></label>
            <label>{t('publicDescription')}<Textarea name="public_description" defaultValue={current.public_description ?? ''} maxLength={2000} /></label>
            <div className="org-panel-actions"><Button type="submit" disabled={write.isPending}>{t('save')}</Button></div>
          </form>
        </> : <dl className="org-breakdown">
          {([['name', current.name], ['email', current.email], ['organizationType', current.organization_type], ['description', current.description],
            ['slug', current.slug], ['publicDescription', current.public_description ?? '—']] as const).map(([key, value]) => <div key={key}><dt>{t(key)}</dt><dd>{value}</dd></div>)}
        </dl>}
      </Panel>
    <div className="org-grid org-equal-panels">
      <Panel title={t('branding')}>
        {logo && <img className="org-mark" src={logo} alt={current.name} referrerPolicy="no-referrer" />}
        {scope.role === 'owner' && <>
          {preview && previewUrl && <img alt={t('logoPreview')} src={previewUrl} className="org-mark" />}
          <FilePicker accept="image/png,image/jpeg,image/webp" formats={t('logoFormats')} file={preview} disabled={write.isPending}
            onChange={(file) => { setPreviewUrl(undefined); setPreview(file) }} />
          {preview && !validLogo(preview) && <p role="alert">{t('logoFormats')}</p>}
          <div className="org-panel-actions"><Button disabled={!preview || !validLogo(preview) || write.isPending} onClick={() => {
            if (!preview || !validLogo(preview)) return
            const data = new FormData()
            data.append('file', preview)
            write.mutate({ url: path + '/logo', method: 'PUT', data }, { onSuccess: () => {
              setPreview(undefined)
              setPreviewUrl(undefined)
            } })
          }}>{t('changeLogo')}</Button></div>
        </>}
      </Panel>
      <Portal path={portalPath} slug={current.slug} />
    </div>
    <Panel title={t('plan')}><p>{plan.data && <>
      <strong>{plan.data.plan.name}</strong> · {new Intl.NumberFormat(t('localeCode'), { style: 'currency', currency: plan.data.plan.currency }).format(Number(plan.data.plan.price))}
      {plan.data.plan.code === 'pro' && <> / {t('perMonth')}</>}
    </>}</p>
        {plan.error && <QueryError error={plan.error} retry={plan.refetch} />}{usage.error && <QueryError error={usage.error} retry={usage.refetch} />}
        {usage.data && <QuotaCards usage={usage.data} embedded />}
      </Panel>
      <Panel title={t('ownership')} icon={<ShieldCheck />}>
        {members.error && <QueryError error={members.error} retry={members.refetch} />}
        {owner && <ProfileIdentity name={owner.full_name} role={t('owner')} />}
        {scope.role === 'owner' && <Dialog open={transferOpen} onOpenChange={setTransferOpen}>
          <DialogTrigger asChild><Button className="org-transfer" variant="outline" disabled={eligible.length === 0}>{t('transfer')}</Button></DialogTrigger>
          <DialogContent>
            <DialogTitle>{t('transfer')}</DialogTitle><DialogDescription>{t('transferWarning')}</DialogDescription>
            <form className="org-form" onSubmit={(event) => {
              event.preventDefault()
              const id = Number(new FormData(event.currentTarget).get('target'))
              if (!eligible.some((member) => member.user_id === id)) return
              write.mutate({ url: path + '/members/transfer-ownership', data: { new_owner_id: id } }, { onSuccess: () => {
                setTransferOpen(false)
                const store = useAuthStore.getState()
                if (store.workspace?.id === scope.org && store.session?.token === scope.token) store.select({ ...store.workspace, role: 'admin' })
              } })
            }}>
              <label>{t('member')}<select name="target" required defaultValue=""><option value="">{t('choose')}</option>
                {eligible.map((member) => <option value={member.user_id} key={member.id}>{member.full_name} · {t(member.role)}</option>)}</select></label>
              <label className="org-actions"><input type="checkbox" required />{t('confirmTransfer')}</label>
              <Button type="submit" disabled={write.isPending}>{t('transfer')}</Button>
              {write.error && <QueryError error={write.error} />}
            </form>
          </DialogContent>
        </Dialog>}
      </Panel>
  </>
}

function Portal({ path, slug }: { path: string; slug: string }) {
  const { t } = useTranslation('organization')
  const [copyResult, setCopyResult] = useState<'success' | 'error'>()
  const url = new URL(path, window.location.origin)
  const qr = useMemo(() => {
    try {
      const code = qrcode(0, 'M')
      code.addData(url.href)
      code.make()
      const size = code.getModuleCount()
      const cells: string[] = []
      for (let row = 0; row < size; row += 1) {
        for (let column = 0; column < size; column += 1) {
          if (code.isDark(row, column)) cells.push(`M${column + 4} ${row + 4}h1v1h-1z`)
        }
      }
      return { path: cells.join(''), size: size + 8 }
    } catch {
      return null
    }
  }, [url.href])
  return <Panel title={t('portal')}>
    <p className="org-portal-url">{t('slug')} · <strong>{slug}</strong></p>
    {['localhost', '127.0.0.1', '[::1]'].includes(url.hostname) && <p>{t('localPortal')}</p>}
    {qr && <svg className="org-qr" role="img" aria-label={t('qr')} viewBox={`0 0 ${qr.size} ${qr.size}`} shapeRendering="crispEdges">
      <rect width={qr.size} height={qr.size} fill="#fff" /><path d={qr.path} fill="#101116" />
    </svg>}
    <div className="org-actions">
      <Button variant="outline" onClick={async () => {
        try { await navigator.clipboard.writeText(url.href); setCopyResult('success') } catch { setCopyResult('error') }
      }}><Copy />{t('copy')}</Button>
      <Button variant="outline" asChild><a href={url.href} target="_blank" rel="noopener noreferrer"><ExternalLink />{t('openPortal')}</a></Button>
      {qr && <Button variant="outline" onClick={() => download(new Blob([
        `<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 ${qr.size} ${qr.size}" shape-rendering="crispEdges"><rect width="${qr.size}" height="${qr.size}" fill="white"/><path d="${qr.path}" fill="#101116"/></svg>`,
      ], { type: 'image/svg+xml' }), 'helpdesk-portal.svg')}><Download />{t('downloadQr')}</Button>}
    </div>
    {copyResult && <p role="status">{t(copyResult === 'success' ? 'copied' : 'copyError')}</p>}
  </Panel>
}

import { ArrowRight, Building2, Search } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useInfiniteQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { listSupportOrganizations, supportLogo, type PublicOrganization } from '@/services/api/support'
import { organizationPath } from './supportLinks'
import { SupportHero } from './SupportLayout'

export function OrganizationMark({ organization }: { organization: PublicOrganization }) {
  const logo = supportLogo(organization.logo_url)
  const [failed, setFailed] = useState(false)
  return <span className="support-feature-icon">{logo && !failed
    ? <img src={logo} onError={() => setFailed(true)} referrerPolicy="no-referrer" alt="" className="size-full rounded-[inherit] object-contain" />
    : <Building2 className="size-5" aria-hidden="true" />}</span>
}

export function DirectoryPage() {
  const { t } = useTranslation('support')
  const [search, setSearch] = useState('')
  const [q, setQuery] = useState('')
  useEffect(() => {
    const timer = window.setTimeout(() => setQuery(search.trim()), 250)
    return () => window.clearTimeout(timer)
  }, [search])
  const directory = useInfiniteQuery({
    queryKey: ['support', 'organizations', q],
    queryFn: ({ pageParam, signal }) => listSupportOrganizations(q, pageParam, signal),
    initialPageParam: null as string | null,
    getNextPageParam: ({ next_cursor }) => next_cursor ?? undefined,
  })
  const organizations = directory.data?.pages.flatMap((page) => page.items) ?? []

  return <>
    <SupportHero title={t('nav.directory')} description={t('directory.copy')} />
    <section className="support-width py-6 sm:py-8">
      <div className="mb-5 max-w-xl">
        <label htmlFor="support-search" className="mb-1.5 block text-sm font-semibold">{t('directory.search')}</label>
        <div className="relative"><Search aria-hidden="true" className="absolute start-3 top-3 size-4 text-primary" />
          <Input id="support-search" type="search" maxLength={150} value={search} onChange={(event) => setSearch(event.target.value)} placeholder={t('directory.placeholder')} className="ps-9" /></div>
      </div>
      <h2 className="mb-4 text-2xl font-bold">{t('directory.find')}</h2>
      {directory.isPending && <div role="status" aria-label={t('loading')} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">{[0,1,2,3].map((key) => <Skeleton key={key} className="h-32" />)}</div>}
      {directory.isError && <div role="alert" className="support-panel"><p>{t('errors.unavailable')}</p><Button variant="outline" className="mt-3" onClick={() => void (directory.isFetchNextPageError ? directory.fetchNextPage() : directory.refetch())}>{t('retry')}</Button></div>}
      {directory.isSuccess && organizations.length === 0 && <p role="status" className="support-panel text-muted-foreground">{t(q ? 'directory.noResults' : 'directory.empty')}</p>}
      <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {organizations.map((organization) => <li key={organization.slug} className="support-panel flex flex-col gap-3">
          <div className="flex min-w-0 gap-3"><OrganizationMark organization={organization} /><div className="min-w-0">
            <h3 className="break-words font-bold">{organization.name}</h3><p className="break-words text-sm text-muted-foreground">{organization.organization_type}</p>
          </div></div>
          {organization.public_description && <p className="break-words text-sm text-muted-foreground">{organization.public_description}</p>}
          <Button asChild variant="primary" className="mt-auto"><Link to={organizationPath(organization.slug)}>{t('nav.directory')}<span className="sr-only"> · {organization.name}</span><ArrowRight aria-hidden="true" /></Link></Button>
        </li>)}
      </ul>
      {directory.hasNextPage && <Button variant="outline" className="mt-4" disabled={directory.isFetchingNextPage} onClick={() => void directory.fetchNextPage()}>{t(directory.isFetchingNextPage ? 'loading' : 'directory.more')}</Button>}
      <p className="mt-7 text-sm text-muted-foreground">{t('directory.already')}{' '}<Link className="focus-ring rounded font-semibold text-primary underline" to="/support/recover">{t('nav.recover')}</Link></p>
    </section>
  </>
}

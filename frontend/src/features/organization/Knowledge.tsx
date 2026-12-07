import { WorkspaceSkeleton } from '@/components/common/WorkspaceSkeleton'
import { feedback, feedbackError } from '@/features/notifications/feedback'
import { useId, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { BookOpen, CircleCheck, CircleX, FileCode2, FileText, LoaderCircle, Search, Upload } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Button } from '@/components/ui/button'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { FilePicker } from './FilePicker'
import { Metric } from './Metric'
import { LoadingSpinner } from '@/components/common/LoadingSpinner'
import { Empty, Pager, Panel, QueryError } from '@/features/agent/shared'
import { Source } from '@/features/agent/Source'
import { useDate, useRecordLabel } from '@/features/agent/hooks'
import type { Document, Retrieval } from '@/features/agent/api'
import { orgKey, orgPath, request, useOrganization, useRead, useWrite, type Stats } from './api'

export function Knowledge() {
  const { t } = useTranslation('organization')
  const scope = useOrganization()
  const base = orgPath(scope.org)
  const path = base + '/knowledge'
  const stats = useRead<Stats>(base + '/statistics')
  const searchForm = useId()
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(0)
  const list = useRead<Document[]>(path + '/documents', { status: status || undefined, skip: page * 10, limit: 11 }, true)
  const search = useMutation({
    gcTime: 0,
    mutationFn: (question: string) => request<Retrieval[]>(scope, 'POST', path + '/search', { data: { question, limit: 5 } }),
  })
  const write = useWrite()
  const [file, setFile] = useState<File>()
  const [invalid, setInvalid] = useState(false)
  const [progress, setProgress] = useState<number>()
  const client = useQueryClient()
  const upload = useMutation({
    gcTime: 0,
    mutationFn: (selected: File) => {
      const data = new FormData()
      data.append('file', selected)
      return request(scope, 'POST', path + '/documents', { data, onUploadProgress: setProgress })
    },
    onError: (error: Error) => feedbackError(error),
    onSuccess: () => { feedback('document'); setFile(undefined); void client.invalidateQueries({ queryKey: orgKey(scope) }) },
  })
  function selectFile(selected?: File) {
    upload.reset()
    setProgress(undefined)
    setInvalid(Boolean(selected && (!selected.size || !/\.(pdf|md)$/i.test(selected.name))))
    setFile(selected)
  }
  const date = useDate()
  const record = useRecordLabel()
  const usage = stats.data?.usage.documents
  const docs = list.data?.slice(0, 10) ?? []
  return <>
    <header className="org-hero"><div><h1>{t('knowledge')}</h1><p>{t('knowledgeIntro')}</p></div><BookOpen size={35} aria-hidden="true" /></header>
    {stats.error && <QueryError error={stats.error} retry={stats.refetch} />}
    {usage && stats.data && <><div className="org-metrics">
      <Metric label={t('documents')} value={stats.data.documents.total} icon={FileText} tone="blue" />
      {([['ready', CircleCheck, 'green'], ['processing', LoaderCircle, 'gold'], ['failed', CircleX, 'red']] as const).map(([state, Icon, tone]) =>
        <Metric key={state} label={record(state)} value={stats.data.documents.operational_by_status[state] ?? 0} icon={Icon} tone={tone} />)}
    </div>
    <Panel title={t('usage')}><div className="org-quota org-document-quota"><div data-level={usage.operational >= usage.limit ? 'limit' : usage.operational / usage.limit >= .8 ? 'warning' : 'normal'}>
      <strong>{t('documents')}</strong><span>{usage.operational} / {usage.limit} · {new Intl.NumberFormat(t('localeCode'), { style: 'percent', maximumFractionDigits: 1 }).format(usage.limit ? usage.operational / usage.limit : 0)}</span>
      <progress aria-label={t('documents')} value={usage.operational} max={Math.max(1, usage.limit)} />
      {usage.suspended > 0 && <p>{t('suspended')} · {usage.suspended}</p>}
    </div></div></Panel></>}
    <div className="org-grid org-equal-panels">
      <Panel title={t('upload')} icon={<Upload />}>
        <FilePicker accept=".pdf,.md" formats={t('documentDrop')} file={file} onChange={selectFile} disabled={upload.isPending} />
        <p>{t('uploadHelp')}</p>
        {invalid && <p role="alert">{t('invalidDocumentFile')}</p>}
        {upload.error && <QueryError error={upload.error} />}
        {upload.isSuccess && <p role="status">{t('saved')}</p>}
        {upload.isPending && <progress aria-label={t('upload')} max={1} value={progress} />}
        <div className="org-panel-actions"><Button disabled={!file || invalid || upload.isPending || (usage !== undefined && usage.operational >= usage.limit)}
          onClick={() => { if (file) upload.mutate(file) }}><Upload />{t('upload')}</Button></div>
      </Panel>
      <Panel title={t('semanticSearch')} icon={<Search />}>
        <form id={searchForm} className="org-form" onSubmit={(event) => {
          event.preventDefault()
          const question = String(new FormData(event.currentTarget).get('question') ?? '').trim()
          if (question) search.mutate(question)
        }}>
          <label>{t('question')}<Input name="question" required maxLength={2000} /></label>
        </form>
        {search.isPending && <LoadingSpinner />}{search.error && <QueryError error={search.error} />}
        {search.data?.length === 0 && <Empty />}
        {search.data?.map((item) => <Source key={item.chunk_id} name={item.document_name} text={item.content}
          page={item.page_number} section={item.section_title} score={item.score} />)}
        <div className="org-panel-actions"><Button form={searchForm} type="submit" disabled={search.isPending}><Search />{t('search')}</Button></div>
      </Panel>
    </div>
    <Panel title={t('documents')} action={<label>{t('status')} <select value={status} onChange={(event) => { setStatus(event.target.value); setPage(0) }}>
      <option value="">{t('all')}</option>{['pending', 'processing', 'ready', 'failed'].map((value) => <option key={value} value={value}>{record(value)}</option>)}
    </select></label>}>
      {list.error && <QueryError error={list.error} retry={list.refetch} />}{list.isPending && <WorkspaceSkeleton kind="table" />}
      {list.data && docs.length === 0 && <Empty />}
      {docs.length > 0 && <Table className="org-data-table org-compact-table"><TableHeader><TableRow>
        {(['file', 'fileSize', 'status', 'updated', 'actions'] as const).map((key) => <TableHead key={key} scope="col">{t(key)}</TableHead>)}
      </TableRow></TableHeader><TableBody>{docs.map((doc) => <TableRow key={doc.id}>
        <TableCell><span className="org-table-name">{doc.filename.toLowerCase().endsWith('.md') ? <FileCode2 aria-hidden="true" size={18} /> : <FileText aria-hidden="true" size={18} />}<strong>{doc.filename}</strong></span><small>{doc.file_type?.toUpperCase()}</small></TableCell>
        <TableCell>{Math.ceil(doc.file_size / 1024)} KiB</TableCell>
        <TableCell><Badge tone={doc.quota_suspended ? 'warning' : doc.status === 'ready' ? 'success' : doc.status === 'failed' ? 'danger' : 'info'}>{record(doc.quota_suspended ? 'quota_suspended' : doc.status)}</Badge></TableCell>
        <TableCell>{date(doc.updated_at)}</TableCell><TableCell><div className="org-actions">
          {['failed', 'ready'].includes(doc.status) && !doc.quota_suspended && <Button variant="outline" disabled={write.isPending}
            onClick={() => write.mutate({ url: path + '/documents/' + doc.id + '/reprocess' })}>{t(doc.status === 'ready' ? 'reindex' : 'retry')}</Button>}
          <Button variant="ghost" disabled={write.isPending} onClick={() => {
            if (window.confirm(t('confirmDocument'))) write.mutate({ url: path + '/documents/' + doc.id, method: 'DELETE' }, { onSuccess: () => { if (docs.length === 1) setPage((current) => current === page ? Math.max(0, current - 1) : current) } })
          }}>{t('deactivate')}</Button></div></TableCell></TableRow>)}</TableBody></Table>}
      <Pager page={page + 1} count={docs.length} previous={page ? () => setPage(page - 1) : undefined}
        next={(list.data?.length ?? 0) > 10 ? () => setPage(page + 1) : undefined} />
    </Panel>
  </>
}

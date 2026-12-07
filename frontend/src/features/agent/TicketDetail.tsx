import { WorkspaceSkeleton } from '@/components/common/WorkspaceSkeleton'
import { feedback, feedbackError } from '@/features/notifications/feedback'
import { Activity, FileText, Sparkles } from 'lucide-react'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Source } from './Source'
import { ticketReference, useAgent, useDate, useRecordLabel, priorities } from './hooks'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { DraftGuard, ReplyEditor, RichReply } from './ReplyEditor'
import { Dialog, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from '@/components/ui/dialog'
import { LoadingSpinner } from '@/components/common/LoadingSpinner'
import { PriorityBadge } from '@/components/common/PriorityBadge'
import { StatusBadge } from '@/components/common/StatusBadge'
import { ApiError } from '@/services/api/errors'
import { agentKey, agentRequest, type Answer, type Block, type CursorPage, type Event, type Processing, type Retrieval, type Review, type Ticket } from './api'
import { Empty, Pager, Panel, QueryError, TimelineMark } from './shared'

const active = ['queued', 'classifying', 'retrieving', 'generating']
type Reply = { text: string } | { content: Block[] }
type Action = (path: string, data?: unknown, method?: 'POST' | 'PUT' | 'PATCH') => void

export function TicketDetail() {
  const { ticketId } = useParams()
  const { t } = useTranslation('agent')
  if (!ticketId || !/^\d+$/.test(ticketId) || !Number.isSafeInteger(Number(ticketId)) || Number(ticketId) < 1) {
    return <QueryError error={new ApiError('unexpected', 404)} />
  }
  return <><Link className="agent-link" to="/agent/tickets">← {t('tickets')}</Link><Detail key={ticketId} id={Number(ticketId)} /></>
}

function Detail({ id }: { id: number }) {
  const { t } = useTranslation('agent')
  const { t: priorityLabel } = useTranslation('tickets')
  const scope = useAgent()
  const client = useQueryClient()
  const date = useDate()
  const record = useRecordLabel()
  const key = [...agentKey(scope), 'ticket', id]
  const path = `/tickets/${id}`
  const [cursors, setCursors] = useState([0])
  const cursor = cursors.at(-1) ?? 0
  const [copilotTab, setCopilotTab] = useState('classification')
  const [manualOpen, setManualOpen] = useState(false)
  const manualRegion = useRef<HTMLDetailsElement>(null)
  const [answerPage, setAnswerPage] = useState(0)
  const [manual, setManual] = useState<Reply | null>(null)
  const [manualKey, setManualKey] = useState(0)
  const [dirty, setDirty] = useState(false)
  const [reviewDirty, setReviewDirty] = useState<number[]>([])
  const [pollStart, setPollStart] = useState(() => Date.now())
  const [manualVersion, setManualVersion] = useState<number>()
  const noteDraft = useCallback((answerId: number, value: boolean) => {
    setReviewDirty((ids) => value ? [...new Set([...ids, answerId])] : ids.filter((entry) => entry !== answerId))
  }, [])
  const ticket = useQuery({ queryKey: key, queryFn: ({ signal }) => agentRequest<Ticket>(scope, 'GET', path, { signal }), retry: false })
  const processing = useQuery({
    queryKey: [...key, 'processing'],
    queryFn: ({ signal }) => agentRequest<Processing>(scope, 'GET', path + '/processing', { signal }),
    enabled: Boolean(ticket.data) && !ticket.error,
    refetchInterval: ({ state }) => state.data && active.includes(state.data.state) && !state.error && state.dataUpdatedAt - pollStart < 120_000 ? 3000 : false,
    refetchIntervalInBackground: false,
  })
  const answers = useQuery({
    queryKey: [...key, 'answers', answerPage], enabled: Boolean(ticket.data) && !ticket.error,
    queryFn: ({ signal }) => agentRequest<Answer[]>(scope, 'GET', path + '/answers', { signal, params: { skip: answerPage * 10, limit: 11 } }),
  })
  const events = useQuery({
    queryKey: [...key, 'events', cursor], enabled: Boolean(ticket.data) && !ticket.error,
    queryFn: ({ signal }) => agentRequest<CursorPage<Event>>(scope, 'GET', path + '/events', { signal, params: { cursor, limit: 10 } }),
  })
  const retrieval = useMutation({
    gcTime: 0,
    mutationFn: () => agentRequest<Retrieval[]>(scope, 'GET', path + '/retrieval'),
  })
  const mutation = useMutation({
    gcTime: 0,
    mutationFn: ({ url, data, method, version }: { url: string; data?: unknown; method: 'POST' | 'PUT' | 'PATCH'; version: number }) =>
      agentRequest(scope, method, path + url, { data, params: { expected_version: version } }),
    onSuccess: async (_, { url }) => {
      feedback(['/classify', '/processing/retry', '/answers/generate'].includes(url) ? 'aiQueued'
        : url.endsWith('/publish') ? 'published' : 'saved')
      void client.invalidateQueries({ queryKey: ['private', 'inbox', scope.user] })
      if (url === '/answers/manual') { setManual(null); setManualKey((value) => value + 1); setManualVersion(undefined) }
      if (['/classify', '/processing/retry', '/answers/generate'].includes(url)) setPollStart(Date.now())
      retrieval.reset()
      await client.invalidateQueries({ queryKey: agentKey(scope) })
    },
    onError: async (error) => { feedbackError(error); await client.invalidateQueries({ queryKey: key }) },
  })
  const trackManual = useCallback((value: boolean) => {
    setDirty(value)
    if (value && ticket.data) setManualVersion((version) => version ?? ticket.data?.business_version)
  }, [ticket.data])
  const processingState = processing.data?.state
  useEffect(() => {
    if (processingState && !active.includes(processingState)) {
      void client.invalidateQueries({ queryKey: [...agentKey(scope), 'ticket', id], predicate: (query) => !query.queryKey.includes('processing') })
    }
  }, [client, scope, id, processingState])
  if (ticket.isError) return <QueryError error={ticket.error} retry={ticket.refetch} />
  if (!ticket.data) return <WorkspaceSkeleton kind="details" />
  const current = ticket.data
  const act: Action = (url, data, method = 'POST') => mutation.mutate({ url, data, method, version: current.business_version })
  const working = mutation.isPending
  const pipelineActive = active.includes(processing.data?.state ?? '')
  const editable = current.status === 'pending' || current.status === 'in_progress'
  const currentDraft = answerPage === 0 ? answers.data?.find((answer) => !answer.obsolete_at) : undefined
  const currentAnswer = answerPage === 0 ? answers.data?.find((answer) => answer.origin === 'ai' && !answer.obsolete_at) : undefined
  const pollStopped = pipelineActive && processing.dataUpdatedAt - pollStart >= 120_000

  return <>
    <DraftGuard dirty={dirty || reviewDirty.length > 0} />
    <header className="agent-heading"><div><p>{ticketReference(id)} · {date(current.updated_at)}</p><h1>{current.subject}</h1></div>
      <div className="agent-inline"><Button variant="outline" disabled={working || ticket.isFetching} onClick={() => { setPollStart(Date.now()); void client.invalidateQueries({ queryKey: key }) }}>{t('refresh')}</Button><StatusBadge status={current.status} /><PriorityBadge urgency={current.urgency} /></div></header>
    <div className="agent-actions">
      {current.status === 'pending' && <Button disabled={working} onClick={() => act('/status', { status: 'in_progress' }, 'PATCH')}>{t('startWork')}</Button>}
      {current.status === 'resolved' && <Button disabled={working} onClick={() => act('/status', { status: 'closed' }, 'PATCH')}>{t('closeTicket')}</Button>}

    </div>
    {mutation.isError && <QueryError error={mutation.error} />}
    {mutation.isSuccess && <p role="status">{t(mutation.variables.url.endsWith('/publish') ? 'publishedSuccessfully' : 'updatedSuccessfully')}</p>}
    <div className="agent-detail-grid">
      <div className="agent-stack">
        <Panel title={t('request')} icon={<FileText />}><div className="agent-customer"><strong>{current.requester_name}</strong><p>{current.requester_email}</p></div><p className="agent-text">{current.description}</p><p>{t('channel')} · {current.channel} · {date(current.created_at)}</p></Panel>
        <Panel title={t('history')} icon={<Activity />}><details open><summary>{t('timeline')}</summary>
          {events.error && <QueryError error={events.error} retry={events.refetch} />}
          {events.isPending && <LoadingSpinner />}
          {events.data?.items.length === 0 && <Empty />}
          <ul className="agent-timeline">{events.data?.items.map((event) => <li key={event.id}><TimelineMark kind={event.kind} />{record(event.kind)} · {date(event.at)}</li>)}</ul>
          <Pager page={cursors.length} count={events.data?.items.length ?? 0}
            previous={cursors.length > 1 ? () => setCursors(cursors.slice(0, -1)) : undefined}
            next={events.data?.next_cursor != null ? () => setCursors([...cursors, events.data!.next_cursor!]) : undefined} /></details>
        </Panel>
      </div>
      <div className="agent-stack agent-copilot">
        <Panel title={t('copilot')} icon={<Sparkles />}>
          <p>{t('humanReview')}</p>
          {processing.data && <PipelineProgress job={processing.data} classified={Boolean(current.classified_at)} hasSources={Boolean(currentAnswer?.sources.length)} />}
          {processing.data?.state === 'skipped' && processing.data.result && <p>{record(processing.data.result)}</p>}
          {processing.data?.attempts ? <p>{t('attempts', { count: processing.data.attempts })}</p> : null}
          {processing.error && <QueryError error={processing.error} retry={processing.refetch} />}
          {pollStopped && <p>{t('pollStopped')}</p>}
          <div className="agent-actions">
            {editable && <Button variant="outline" disabled={working || pipelineActive || !processing.data} onClick={() => act('/answers/generate')}>{t('generate')}</Button>}
            {editable && <Button variant="ghost" onClick={() => { setManualOpen(true); setCopilotTab('reply'); requestAnimationFrame(() => manualRegion.current?.querySelector('summary')?.focus()) }}>{t('manual')}</Button>}
            {editable && processing.data?.state === 'failed' && <Button variant="outline" disabled={working} onClick={() => act('/processing/retry')}>{t('retryIA')}</Button>}

          </div>
        </Panel>
        <Tabs value={copilotTab} onValueChange={setCopilotTab}>
          <TabsList aria-label={t('copilot')}>
            <TabsTrigger value="classification">{t('classification')}</TabsTrigger>
            <TabsTrigger value="sources">{t('sourceTab')}</TabsTrigger>
            <TabsTrigger value="reply">{t('replyTab')}</TabsTrigger>
          </TabsList>
          <TabsContent value="classification" forceMount>
<Panel title={t('classification')}>
          {current.classification_status && <p>{t('pipelineState', { state: record(current.classification_status) })}{current.classified_at && ` · ${date(current.classified_at)}`}</p>}
          {current.classification_details?.model_version && <p>{t('modelVersion', { version: current.classification_details.model_version })}</p>}
          {(['category', 'intent'] as const).map((field) => {
            const score = current.classification_details?.confidence?.[field]
            return score?.type === 'uncalibrated_model_score' && Number.isFinite(score.value)
              ? <p key={field}>{t('modelScore', { field: t(field), score: score.value.toFixed(3) })}</p>
              : null
          })}
          {editable ? <form key={current.business_version} className="agent-filters" onSubmit={(event) => {
            event.preventDefault()
            const form = new FormData(event.currentTarget)
            act('', Object.fromEntries(['category', 'intent', 'urgency', 'language'].map((field) => [field, String(form.get(field) ?? '').trim() || null])), 'PUT')
          }}>
            {(['category', 'intent', 'language'] as const).map((field) => <label key={field}>{t(field)}
              <Input maxLength={field === 'language' ? 30 : 100} name={field} defaultValue={current[field] ?? ''} /></label>)}
            <label>{t('priority')}<select name="urgency" defaultValue={current.urgency ?? ''}>
              <option value="">{t('unspecified')}</option>
              {priorities.map((priority) => <option key={priority} value={priority}>{priorityLabel(`urgency.${priority}`)}</option>)}
            </select></label>
            <Button type="submit" disabled={working}>{t('saveClassification')}</Button>
            <Button type="button" variant="outline" disabled={working || pipelineActive} onClick={() => act('/classify')}>{t('classify')}</Button>
          </form> : <p>{[current.category, current.intent, current.language].filter(Boolean).join(' · ') || '—'}</p>}
        </Panel>
          </TabsContent>
          <TabsContent value="sources" forceMount>
            <Panel title={t('sourceTab')}>
              {currentAnswer && currentAnswer.sources.length > 0 && <div className="agent-stack">
                <h3>{t('savedSources')}</h3>
                {currentAnswer.sources.map((item) => <Source key={item.chunk_id} name={item.document_name} page={item.page_number}
                  section={item.section_title} text={item.source_excerpt} score={item.retrieval_score} />)}
              </div>}
              <Button variant="outline" disabled={retrieval.isPending} onClick={() => retrieval.mutate()}>{t('retrieve')}</Button>
              {retrieval.isPending && <LoadingSpinner />}
          {retrieval.error && <QueryError error={retrieval.error} />}
          {retrieval.data?.length === 0 && <Empty />}
          {retrieval.data?.map((item) => <Source key={item.chunk_id} name={item.document_name} page={item.page_number} section={item.section_title} text={item.content} score={item.score} />)}
            </Panel>
          </TabsContent>
          <TabsContent value="reply" forceMount className="agent-stack">
        {current.final_response && <Panel title={t('published')}><p className="agent-text">{current.final_response}</p></Panel>}
        <Panel title={t('answers')}>
          {answers.error && <QueryError error={answers.error} retry={answers.refetch} />}
          {answers.isPending && <LoadingSpinner />}
          {answers.data?.length === 0 && <Empty />}
                    {currentDraft && <AnswerCard key={currentDraft.id} answer={currentDraft} path={path} ticket={current} act={act} working={working} onDirty={noteDraft} />}
          {answers.data?.slice(0, 10).filter((answer) => answer.id !== currentDraft?.id).map((answer) =>
            <details className="agent-draft-history" key={answer.id}><summary>{t(answer.origin === 'ai' ? 'suggestion' : 'manual')} · {date(answer.created_at)}</summary>
              <AnswerCard answer={answer} path={path} ticket={current} act={act} working={working} onDirty={noteDraft} />
            </details>
          )}
          <Pager page={answerPage + 1} count={Math.min(10, answers.data?.length ?? 0)}
            previous={answerPage > 0 ? () => setAnswerPage(answerPage - 1) : undefined}
            next={(answers.data?.length ?? 0) > 10 ? () => setAnswerPage(answerPage + 1) : undefined} />
        </Panel>
        {editable && <Panel title={t('manual')}><details ref={manualRegion} open={manualOpen} onToggle={(event) => setManualOpen(event.currentTarget.open)}><summary>{t('replyText')}</summary>
          <form className="agent-stack" onSubmit={(event) => {
            event.preventDefault()
            if (manual && manualVersion === current.business_version) act('/answers/manual', manual)
          }}>
            <ReplyEditor key={manualKey} onChange={setManual} onDirty={trackManual} />
            {manual && manualVersion && manualVersion !== current.business_version && <Button type="button" variant="outline" onClick={() => setManualVersion(current.business_version)}>{t('recheckDraft')}</Button>}
            <Button type="submit" disabled={working || !manual || manualVersion !== current.business_version}>{t('saveDraft')}</Button>
          </form>
        </details></Panel>}
          </TabsContent>
        </Tabs>
      </div>
    </div>
  </>
}

function AnswerCard({ answer, path, ticket, act, working, onDirty }: { answer: Answer; path: string; ticket: Ticket; act: Action; working: boolean; onDirty: (id: number, value: boolean) => void }) {
  const { t } = useTranslation('agent')
  const scope = useAgent()
  const date = useDate()
  const record = useRecordLabel()
  const [reviewOpen, setReviewOpen] = useState(false)
  const [publishVersion, setPublishVersion] = useState<number>()
  const [correction, setCorrection] = useState<Reply | null>(null)
  const [reviewVersion, setReviewVersion] = useState<number>()
  const trackDraft = useCallback((dirty: boolean) => {
    onDirty(answer.id, dirty)
    if (dirty) setReviewVersion((existing) => existing ?? ticket.business_version)
  }, [answer.id, onDirty, ticket.business_version])
  const reviews = useQuery({
    queryKey: [...agentKey(scope), 'ticket', ticket.id, 'reviews', answer.id], enabled: reviewOpen,
    queryFn: ({ signal }) => agentRequest<Review[]>(scope, 'GET', path + `/answers/${answer.id}/reviews`, { signal }),
  })
  const base = `/answers/${answer.id}`
  const editable = !answer.obsolete_at && answer.generation_status === 'generated' && ['pending', 'in_progress'].includes(ticket.status)
  const pending = answer.review_status === 'pending'
  const validated = Boolean(answer.validated_at)
  return <article className="agent-answer">
    <h3>#{answer.id} · {t(answer.origin === 'ai' ? 'suggestion' : 'manual')}</h3>
    <p>{date(answer.created_at)} · {record(answer.obsolete_at ? 'obsolete' : answer.review_status)}</p>
    {answer.generation_status !== 'generated' && <p>{t('pipelineState', { state: record(answer.generation_status) })}</p>}
    {answer.model_name && <p>{answer.model_name}</p>}
    {answer.content ? <RichReply blocks={answer.content} /> : answer.generated_text && <p className="agent-text">{answer.generated_text}</p>}
    {answer.sources.map((item) => <Source key={item.chunk_id} name={item.document_name} page={item.page_number} section={item.section_title}
      text={item.source_excerpt} score={item.retrieval_score} />)}
    {editable && pending && <form className="agent-stack" onSubmit={(event) => {
      event.preventDefault()
      const values = new FormData(event.currentTarget)
      if (correction && (!reviewVersion || reviewVersion === ticket.business_version)) act(base + '/correct', { ...correction, comment: String(values.get('comment') ?? '').trim() || null })
    }}>
      <ReplyEditor initial={answer.generated_text ?? ''} onChange={setCorrection} onDirty={trackDraft} />
      {reviewVersion && reviewVersion !== ticket.business_version && <Button type="button" variant="outline" onClick={() => setReviewVersion(ticket.business_version)}>{t('recheckDraft')}</Button>}
      <label>{t('comment')}<Input name="comment" maxLength={2000} /></label>
      <div className="agent-actions">
        <Button type="button" disabled={working} onClick={(event) => {
          const form = event.currentTarget.form
          act(base + '/accept', { comment: form ? String(new FormData(form).get('comment') ?? '').trim() || null : null })
        }}>{t('accept')}</Button>
        <Button variant="outline" type="submit" disabled={working || !correction || Boolean(reviewVersion && reviewVersion !== ticket.business_version)}>{t('correct')}</Button>
        <Button variant="destructive" type="button" disabled={working} onClick={(event) => {
          const form = event.currentTarget.form
          act(base + '/reject', { comment: form ? String(new FormData(form).get('comment') ?? '').trim() || null : null })
        }}>{t('reject')}</Button>
      </div>
    </form>}
    {editable && !validated && ['accepted', 'corrected'].includes(answer.review_status) && <Button disabled={working} onClick={() => act(base + '/validate')}>{t('validate')}</Button>}
    {validated && <p>{t('validated')} · {date(answer.validated_at!)}</p>}
    {editable && validated && ticket.status === 'in_progress' && <Dialog open={publishVersion !== undefined} onOpenChange={(open) => setPublishVersion(open ? ticket.business_version : undefined)}>
      <DialogTrigger asChild><Button disabled={working}>{t('publish')}</Button></DialogTrigger>
      <DialogContent><DialogTitle>{t('publish')}</DialogTitle><DialogDescription>{t('publishWarning')}</DialogDescription>
        <Button disabled={working || publishVersion !== ticket.business_version} onClick={() => { setPublishVersion(undefined); act(base + '/publish') }}>{t('confirmPublish')}</Button>
      </DialogContent>
    </Dialog>}
    <Button variant="ghost" aria-expanded={reviewOpen} onClick={() => setReviewOpen(!reviewOpen)}>{t('reviews')}</Button>
    {reviewOpen && <div>
      {reviews.error && <QueryError error={reviews.error} retry={reviews.refetch} />}
      {reviews.isPending && <LoadingSpinner />}
      {reviews.data?.length === 0 && <Empty />}
      {reviews.data?.map((review) => <article key={review.id}><p>{record(review.decision)} · {date(review.created_at)}</p>
        {review.corrected_text && <p className="agent-text">{review.corrected_text}</p>}{review.comment && <p className="agent-text">{review.comment}</p>}</article>)}
    </div>}
  </article>
}

function PipelineProgress({ job, classified, hasSources }: { job: Processing; classified: boolean; hasSources: boolean }) {
  const { t } = useTranslation('agent')
  const record = useRecordLabel()
  const stages = ['classifying', 'retrieving', 'generating'] as const
  const stage = stages.findIndex((value) => value === job.stage)
  return <><p className="agent-pipeline-status" role="status">{record(job.state)}</p>
    <ol className="agent-pipeline" aria-label={t('copilot')}>{stages.map((step, index) => {
    const done = index === 0 ? classified : index === 1 ? hasSources || (job.state === 'completed' && job.stage === 'retrieving') : false
    const state = job.state === 'skipped' ? 'skipped'
      : stage === index ? job.state === 'completed' && job.result === 'abstained' ? 'abstained'
        : job.state === step ? 'processing' : job.state
      : done ? 'completed' : stage !== -1 && index > stage && job.state !== 'completed' ? 'pending' : 'unknown'
    return <li key={step} data-state={state}><span>{index + 1}</span><div><strong>{record(step)}</strong>
      <small>{state === 'unknown' ? t('pipelineUnknown') : record(state)}</small></div></li>
  })}</ol></>
}
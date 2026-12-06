import { ArrowRight, Bot, CircleCheck, RotateCcw, Ticket } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Label } from '@/components/ui/label'
import { Progress } from '@/components/ui/progress'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Textarea } from '@/components/ui/textarea'
import { demoScenarios, type DemoScenario } from '../data/demoScenarios'
import { demoStages, useDemoWorkflow } from '../hooks/useDemoWorkflow'

const scenarios = Object.keys(demoScenarios) as DemoScenario[]
const nextActions = { ready: 'analyze', classification: 'retrieve', knowledge: 'generate' } as const

export function InteractiveDemoSection() {
  const { t } = useTranslation('landing', { keyPrefix: 'demo' })
  const [state, dispatch] = useDemoWorkflow()
  const { scenario, stage, draft, manual } = state
  const step = demoStages.indexOf(stage) + 1
  const ticket = demoScenarios[scenario]
  const nextAction = stage === 'ready' || stage === 'classification' || stage === 'knowledge' ? nextActions[stage] : null
  const status = stage === 'published' ? 'resolved' : stage === 'ready' ? 'pending' : 'in_progress'

  return (
    <section id="demo" tabIndex={-1} aria-labelledby="demo-title" className="focus-ring border-b border-border bg-background">
      <div className="mx-auto max-w-7xl px-5 py-section sm:px-8">
        <header className="mb-7 max-w-2xl">
          <p className="mb-3 text-xs font-bold tracking-widest text-primary uppercase">{t('eyebrow')}</p>
          <h2 id="demo-title" className="text-[clamp(1.75rem,4vw,2.75rem)] leading-tight font-extrabold tracking-tight text-balance">{t('title')}</h2>
          <p className="mt-3 text-muted-foreground">{t('description')}</p>
          <Badge className="mt-4">{t('fictional')}</Badge>
        </header>
        <div className="overflow-hidden rounded-xl border border-border bg-muted/45">
          <div className="flex flex-wrap items-end justify-between gap-3 border-b border-border bg-card p-4 sm:px-6">
            <div className="w-full min-w-0 sm:max-w-64">
              <Label htmlFor="demo-scenario" className="mb-1.5">{t('scenario')}</Label>
              <Select value={scenario} onValueChange={(value: DemoScenario) => dispatch({ type: 'scenario', scenario: value })}>
                <SelectTrigger id="demo-scenario"><SelectValue /></SelectTrigger>
                <SelectContent>
                  {scenarios.map((key) => <SelectItem key={key} value={key}>{t(`scenarios.${key}`)}</SelectItem>)}
                </SelectContent>
              </Select>
            </div>
            <Button variant="outline" onClick={() => dispatch({ type: 'reset' })}><RotateCcw aria-hidden="true" />{t('actions.reset')}</Button>
          </div>
          <div className="grid items-start gap-4 p-3 sm:p-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
            <Card className="min-w-0 space-y-4 p-4 shadow-none sm:p-5">
              <h3 className="flex items-center gap-2 text-sm font-bold"><Ticket aria-hidden="true" className="size-4 text-primary" />{t('ticket')}</h3>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-mono text-xs text-muted-foreground">{ticket.reference}</span>
                <Badge className={status === 'resolved' ? 'bg-success-soft text-success' : undefined}>{t(`status.${status}`)}</Badge>
              </div>
              <div lang="en" className="space-y-2">
                <h4 className="font-bold">{ticket.subject}</h4>
                <p className="text-sm leading-relaxed">{ticket.description}</p>
              </div>
              <div className="border-t border-border pt-3 text-sm text-muted-foreground">
                <p>{t('customer', { name: 'Alex Demo' })}</p>
                <p className="mt-1">{t('languageNote')}</p>
              </div>
            </Card>
            <Card className="min-w-0 space-y-4 p-4 shadow-none sm:p-5">
              <h3 className="flex items-center gap-2 text-sm font-bold"><Bot aria-hidden="true" className="size-4 text-primary" />{t('copilot')}</h3>
              <p role="status" className="text-sm font-semibold">{t('progress', { step, stage: t(`stages.${stage}`) })}</p>
              <Progress value={step} max={demoStages.length} aria-label={t('progressLabel')} />
              {stage === 'ready' && <p className="text-sm text-muted-foreground">{t('readyHelp')}</p>}
              {step >= 2 && (
                <dl className="grid grid-cols-2 gap-3 rounded-lg border border-border bg-muted/50 p-3 text-sm [overflow-wrap:anywhere]">
                  <div><dt className="text-muted-foreground">{t('classification.language')}</dt><dd>{t('classification.english')}</dd></div>
                  <div><dt className="text-muted-foreground">{t('classification.category')}</dt><dd>{t(`categories.${ticket.category}`)}</dd></div>
                  <div><dt className="text-muted-foreground">{t('classification.intent')}</dt><dd>{t(`intents.${ticket.intent}`)}</dd></div>
                  <div><dt className="text-muted-foreground">{t('classification.urgency')}</dt><dd>{t(`urgencies.${ticket.urgency}`)}</dd></div>
                </dl>
              )}
              {step >= 3 && (
                <details open={stage === 'knowledge'} className="rounded-lg border border-border p-3 text-sm">
                  <summary className="focus-ring cursor-pointer font-semibold">{t('knowledge')}</summary>
                  <div lang="en" className="mt-2 space-y-1"><p className="font-medium">{ticket.source}</p><p className="text-muted-foreground">{ticket.excerpt}</p></div>
                </details>
              )}
              {nextAction && <Button onClick={() => dispatch({ type: nextAction })}>{t(`actions.${nextAction}`)}<ArrowRight aria-hidden="true" /></Button>}
              {stage === 'draft' && (
                <div className="space-y-3">
                  <Label htmlFor="demo-reply">{t(manual ? 'manualReply' : 'draftReply')}</Label>
                  <Textarea id="demo-reply" rows={5} value={draft} onChange={(event) => dispatch({ type: 'edit', text: event.target.value })} />
                  <div className="flex flex-wrap gap-2">
                    <Button disabled={!draft.trim()} onClick={() => dispatch({ type: 'approve' })}>{t('actions.approve')}</Button>
                    {!manual && <Button variant="outline" onClick={() => dispatch({ type: 'reject' })}>{t('actions.reject')}</Button>}
                  </div>
                </div>
              )}
              {(stage === 'review' || stage === 'published') && (
                <div className="space-y-3">
                  <p className="flex items-center gap-2 rounded-lg bg-success-soft p-3 text-sm font-semibold text-success">
                    <CircleCheck aria-hidden="true" className="size-4 shrink-0" />{t(stage === 'review' ? 'approved' : 'published')}
                  </p>
                  <p className="whitespace-pre-wrap rounded-lg border border-border p-3 text-sm [overflow-wrap:anywhere]">{draft}</p>
                  {stage === 'review' ? (
                    <div className="flex flex-wrap gap-2">
                      <Button onClick={() => dispatch({ type: 'publish' })}>{t('actions.publish')}</Button>
                      <Button variant="outline" onClick={() => dispatch({ type: 'revise' })}>{t('actions.revise')}</Button>
                    </div>
                  ) : <p className="text-sm text-muted-foreground">{t('publicationNote')}</p>}
                </div>
              )}
            </Card>
          </div>
        </div>
      </div>
    </section>
  )
}

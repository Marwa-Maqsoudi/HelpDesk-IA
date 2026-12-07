import { feedback, feedbackError } from '@/features/notifications/feedback'
import { useRef, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { ArrowRight, CheckCircle2, CircleAlert, CreditCard, ShieldCheck } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from '@/components/ui/dialog'
import { QueryError } from '@/features/agent/shared'
import { ApiError } from '@/services/api/errors'
import { orgKey, request } from '@/features/organization/api'
import { useBilling, type Operation, type Outcome, type Payment, type Plan } from './billing'

export function Checkout({ operation, plan }: { operation: Operation; plan: Plan }) {
  const { t, scope, base, money } = useBilling()
  const client = useQueryClient()
  const [open, setOpen] = useState(false)
  const [selectedOperation, setSelectedOperation] = useState(operation)
  const [reviewed, setReviewed] = useState(false)
  const [outcome, setOutcome] = useState<Outcome>('success')
  const intent = useRef<{ key: string; outcome: Outcome } | undefined>(undefined)
  const busy = useRef(false)
  const mutation = useMutation({
    gcTime: 0, retry: false,
    mutationFn: (attempt: { key: string; outcome: Outcome }) => request<Payment>(scope, 'POST', base + '/' + selectedOperation, {
      data: { result: attempt.outcome }, idempotencyKey: attempt.key,
    }),
    onSuccess: (result) => feedback(result.status === 'success' ? 'paymentSuccess' : 'paymentFailed'),
    onError: (error: Error) => feedbackError(error),
    onSettled: async () => {
      busy.current = false
      await Promise.all([client.invalidateQueries({ queryKey: orgKey(scope) }),
        client.invalidateQueries({ queryKey: ['private', 'inbox', scope.user] })])
    },
  })
  const status = mutation.error instanceof ApiError ? mutation.error.status : undefined
  const refused = status !== undefined && status >= 400 && status < 500 && status !== 408 && status !== 429

  function reset() {
    intent.current = undefined
    setReviewed(false)
    setOutcome('success')
    mutation.reset()
  }

  function submit() {
    if (busy.current || mutation.isPending || mutation.isSuccess || refused) return
    busy.current = true
    intent.current ??= { key: crypto.randomUUID(), outcome }
    mutation.mutate(intent.current)
  }

  return <Dialog open={open} onOpenChange={(next) => {
    if (busy.current || mutation.isPending) return
    if (!next && (!mutation.isError || refused)) reset()
    if (next && !mutation.isError) setSelectedOperation(operation)
    setOpen(next)
  }}>
    <DialogTrigger asChild><Button variant="gradient"><CreditCard />{t(operation)}</Button></DialogTrigger>
    <DialogContent className="billing-dialog">
      <DialogTitle>{t(selectedOperation)}</DialogTitle>
      <DialogDescription>{t('academic')}</DialogDescription>
      {mutation.data ? <div className="billing-result" data-success={mutation.data.status === 'success'} role="status">
        {mutation.data.status === 'success' ? <CheckCircle2 /> : <CircleAlert />}
        <div><strong>{t(mutation.data.status === 'success' ? 'successfulResult' : 'failedResult')}</strong>
          <p>{t(mutation.data.status === 'success' ? 'serverConfirmed' : 'failedUnchanged')}</p></div>
        <Button asChild variant="outline"><Link to="/organization/payments">{t('payments')}<ArrowRight /></Link></Button>
      </div> : <>
        <dl className="billing-order"><div><dt>{t('targetPlan')}</dt><dd>{plan.name}</dd></div>
          <div><dt>{t('amount')}</dt><dd>{money(plan.price, plan.currency)}</dd></div></dl>
        <p>{t(selectedOperation === 'renew' ? 'renewTerms' : 'upgradeTerms')}</p>
        {!reviewed ? <Button onClick={() => setReviewed(true)}>{t('continue')}</Button>
          : <form className="billing-checkout" onSubmit={(event) => { event.preventDefault(); submit() }}>
            <div className="billing-card" aria-hidden="true"><CreditCard /><strong>HelpDesk IA</strong><span>•••• •••• •••• 4242</span><small>{t('demoCard')}</small></div>
            <fieldset disabled={mutation.isPending || mutation.isError}><legend>{t('scenario')}</legend>
              <label><input type="radio" name="outcome" value="success" checked={outcome === 'success'} onChange={() => setOutcome('success')} />{t('success')}</label>
              <label><input type="radio" name="outcome" value="failed" checked={outcome === 'failed'} onChange={() => setOutcome('failed')} />{t('failed')}</label>
            </fieldset>
            <p className="billing-caption"><ShieldCheck size={16} />{t('noBankData')}</p>
            {mutation.error && <><QueryError error={mutation.error} />{!refused && <p>{t('retrySame')}</p>}</>}
            {refused ? <Button onClick={() => { reset(); setOpen(false) }}>{t('close', { ns: 'common' })}</Button>
              : <Button type="submit" disabled={mutation.isPending}>{t(mutation.isPending ? 'processing' : mutation.isError ? 'retryPayment' : 'simulate')}</Button>}
          </form>}
      </>}
    </DialogContent>
  </Dialog>
}

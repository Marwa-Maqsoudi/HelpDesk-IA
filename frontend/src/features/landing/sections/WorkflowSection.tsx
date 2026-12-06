import { ArrowRight, CircleCheck, Cpu, FilePenLine, Search, Ticket, UserCheck } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { WorkflowNetwork } from '../components/WorkflowNetwork'
import './workflow.css'

const steps = [
  { key: 'submit', icon: Ticket },
  { key: 'classify', icon: Cpu },
  { key: 'retrieve', icon: Search },
  { key: 'draft', icon: FilePenLine },
  { key: 'review', icon: UserCheck },
  { key: 'publish', icon: CircleCheck },
] as const

export function WorkflowSection() {
  const { t } = useTranslation('landing')

  return (
    <section id="workflow" tabIndex={-1} aria-labelledby="workflow-title" className="landing-container landing-block focus-ring">
      <div className="workflow-layout">
        <div className="min-w-0">
          <h2 id="workflow-title" className="landing-heading">{t('workflow.title')}</h2>
          <p className="mt-2 text-sm text-muted-foreground">{t('workflow.description')}</p>
          <ol className="workflow-steps mt-5">
            {steps.map(({ key, icon: Icon }, index) => (
              <li key={key} className="workflow-step">
                <span className="workflow-icon"><Icon aria-hidden="true" className="size-6" strokeWidth={1.75} /></span>
                <div>
                  <h3 className="text-sm font-bold"><span className="workflow-number">{String(index + 1).padStart(2, '0')}.</span> {t(`workflow.steps.${key}.title`)}</h3>
                  <p className="mt-1 text-sm leading-snug text-muted-foreground">{t(`workflow.steps.${key}.description`)}</p>
                </div>
                {index < steps.length - 1 && <ArrowRight aria-hidden="true" className="workflow-arrow size-4" />}
              </li>
            ))}
          </ol>
        </div>
        <WorkflowNetwork />
      </div>
    </section>
  )
}

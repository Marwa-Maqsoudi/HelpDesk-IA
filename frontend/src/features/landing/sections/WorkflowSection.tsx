import { ArrowRight, CircleCheck, Cpu, FilePenLine, Search, Ticket, UserCheck } from 'lucide-react'
import { useTranslation } from 'react-i18next'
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
      <header>
        <h2 id="workflow-title" className="landing-heading">{t('workflow.title')}</h2>
        <p className="mt-2 text-sm text-muted-foreground">{t('workflow.description')}</p>
      </header>
      <ol className="workflow-steps">
        {steps.map(({ key, icon: Icon }, index) => (
          <li key={key} className="workflow-step" style={{ animationDelay: `${index * 1.25}s` }}>
            <span className="workflow-icon"><Icon aria-hidden="true" size={26} strokeWidth={1.75} /></span>
            <span className="workflow-number" aria-hidden="true">{String(index + 1).padStart(2, '0')}</span>
            <h3>{t(`workflow.steps.${key}.title`)}</h3>
            {index < steps.length - 1 && <div aria-hidden="true" className="workflow-connector">
              <span /><ArrowRight size={15} />
            </div>}
          </li>
        ))}
      </ol>
    </section>
  )
}

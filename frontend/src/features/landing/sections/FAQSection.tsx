import { ChevronDown } from 'lucide-react'
import { Accordion } from 'radix-ui'
import { useTranslation } from 'react-i18next'

const questions = ['product', 'join', 'customer', 'automation', 'languages', 'security', 'plans', 'payments'] as const

export function FAQSection() {
  const { t } = useTranslation('landing', { keyPrefix: 'faq' })

  return (
    <section id="faq" tabIndex={-1} aria-labelledby="faq-title" className="focus-ring landing-container landing-block landing-faq">
      <div className="min-w-0">
        <header className="landing-faq-heading">
          <h2 id="faq-title" className="landing-heading">{t('title')}</h2>
          <p className="mt-3 text-muted-foreground">{t('description')}</p>
        </header>
        <Accordion.Root type="single" collapsible className="landing-faq-list">
          {questions.map((question) => (
            <Accordion.Item key={question} value={question} className="landing-faq-item">
              <Accordion.Header asChild>
                <h3>
                  <Accordion.Trigger className="group focus-ring flex min-h-12 w-full items-center justify-between gap-3 rounded-md py-2 text-start text-sm font-bold hover:text-primary">
                    {t(`items.${question}.question`)}
                    <ChevronDown aria-hidden="true" className="size-4 shrink-0 text-primary motion-safe:transition-transform group-data-[state=open]:rotate-180" />
                  </Accordion.Trigger>
                </h3>
              </Accordion.Header>
              <Accordion.Content className="landing-faq-answer text-sm leading-relaxed text-muted-foreground">
                <p className="pb-4">{t(`items.${question}.answer`)}</p>
              </Accordion.Content>
            </Accordion.Item>
          ))}
        </Accordion.Root>
      </div>
    </section>
  )
}

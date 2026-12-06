import { ChevronDown } from 'lucide-react'
import { Accordion } from 'radix-ui'
import { useTranslation } from 'react-i18next'

const questions = ['product', 'join', 'customer', 'automation', 'languages', 'security', 'plans', 'payments'] as const

export function FAQSection() {
  const { t } = useTranslation('landing', { keyPrefix: 'faq' })

  return (
    <section id="faq" tabIndex={-1} aria-labelledby="faq-title" className="focus-ring landing-pair-section">
      <div className="min-w-0">
        <header className="mb-4">
          <p className="mb-3 text-xs font-bold tracking-widest text-primary uppercase">{t('eyebrow')}</p>
          <h2 id="faq-title" className="landing-heading">{t('title')}</h2>
          <p className="mt-3 text-muted-foreground">{t('description')}</p>
        </header>
        <Accordion.Root type="single" collapsible className="grid gap-2">
          {questions.map((question) => (
            <Accordion.Item key={question} value={question} className="rounded-lg border border-border bg-card px-3 sm:px-4">
              <Accordion.Header asChild>
                <h3>
                  <Accordion.Trigger className="group focus-ring flex min-h-10 w-full items-center justify-between gap-3 rounded-md py-2 text-start text-sm font-bold hover:text-primary">
                    {t(`items.${question}.question`)}
                    <ChevronDown aria-hidden="true" className="size-4 shrink-0 text-primary motion-safe:transition-transform group-data-[state=open]:rotate-180" />
                  </Accordion.Trigger>
                </h3>
              </Accordion.Header>
              <Accordion.Content className="landing-faq-answer text-sm leading-relaxed text-muted-foreground">
                <div className="pb-3"><p>{t(`items.${question}.answer`)}</p>
                {question === 'plans' && (
                  <a href="#pricing" className="focus-ring mt-2 inline-block rounded-sm font-semibold text-primary underline underline-offset-4">{t('pricingLink')}</a>
                )}
                </div>
              </Accordion.Content>
            </Accordion.Item>
          ))}
        </Accordion.Root>
      </div>
    </section>
  )
}

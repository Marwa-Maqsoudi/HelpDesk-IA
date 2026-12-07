import { useEffect, useRef } from 'react'
import { BenefitsStrip } from '@/features/landing/sections/BenefitsStrip'
import { FAQSection } from '@/features/landing/sections/FAQSection'
import { FeaturesSection } from '@/features/landing/sections/FeaturesSection'
import { FinalCTASection } from '@/features/landing/sections/FinalCTASection'
import { HeroSection } from '@/features/landing/sections/HeroSection'
import { SecuritySection } from '@/features/landing/sections/SecuritySection'
import { WorkflowSection } from '@/features/landing/sections/WorkflowSection'
import { WhyChooseSection } from './sections/WhyChooseSection'
import './landing.css'

export function LandingPage() {
  const content = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const root = content.current
    if (!root || typeof IntersectionObserver === 'undefined') return

    const targets = root.querySelectorAll(
      '#features > header, #features li, #workflow > header, .workflow-steps, ' +
      '#why-us, #security, .landing-faq-heading, .landing-faq-item, .landing-final',
    )
    const observer = new IntersectionObserver((entries) => {
      let questionDelay = 0
      for (const { target, isIntersecting, intersectionRatio } of entries) {
        if (!isIntersecting || intersectionRatio < .12) continue
        if (target instanceof HTMLElement && target.classList.contains('landing-faq-item')) {
          target.style.setProperty('--reveal-delay', `${questionDelay}ms`)
          questionDelay += 150
        }
        target.setAttribute('data-landing-reveal', 'shown')
        observer.unobserve(target)
      }
    }, { threshold: .12, rootMargin: '-72px 0px 0px' })
    targets.forEach((target) => {
      target.setAttribute('data-landing-reveal', 'pending')
      observer.observe(target)
    })
    return () => {
      observer.disconnect()
      targets.forEach((target) => target.removeAttribute('data-landing-reveal'))
    }
  }, [])

  useEffect(() => {
    // The initial fragment can be resolved only after the lazy landing route mounts.
    const section = document.getElementById(window.location.hash.slice(1))
    if (section?.matches('.landing-content section[id]')) section.scrollIntoView()

    const root = content.current
    if (!root || typeof IntersectionObserver === 'undefined') return
    const visible = new Set<Element>()
    const update = (element: Element) => element.setAttribute('data-motion-active',
      String(visible.has(element) && document.visibilityState === 'visible'))
    const observer = new IntersectionObserver((entries) => {
      for (const { target, isIntersecting } of entries) {
        if (isIntersecting) visible.add(target)
        else visible.delete(target)
        update(target)
      }
    }, { threshold: .05 })
    const sections = root.querySelectorAll('.landing-hero, .landing-block, .landing-pair-section, .landing-final-wrap')
    sections.forEach((element) => observer.observe(element))
    const resume = () => sections.forEach(update)
    document.addEventListener('visibilitychange', resume)
    return () => {
      observer.disconnect()
      document.removeEventListener('visibilitychange', resume)
    }
  }, [])

  return (
    <div ref={content} className="landing-sections">
      <HeroSection />
      <BenefitsStrip />
      <FeaturesSection />
      <WorkflowSection />
      <div className="landing-pair landing-trust">
        <WhyChooseSection />
        <SecuritySection />
      </div>
      <FAQSection />
      <FinalCTASection />
    </div>
  )
}

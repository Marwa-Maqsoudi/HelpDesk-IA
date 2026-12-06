import { useEffect } from 'react'
import { BenefitsStrip } from '@/features/landing/sections/BenefitsStrip'
import { FAQSection } from '@/features/landing/sections/FAQSection'
import { FeaturesSection } from '@/features/landing/sections/FeaturesSection'
import { FinalCTASection } from '@/features/landing/sections/FinalCTASection'
import { HeroSection } from '@/features/landing/sections/HeroSection'
import { PricingSection } from '@/features/landing/sections/PricingSection'
import { SecuritySection } from '@/features/landing/sections/SecuritySection'
import { WorkflowSection } from '@/features/landing/sections/WorkflowSection'
import { WhyChooseSection } from './sections/WhyChooseSection'
import './landing.css'

export function LandingPage() {
  useEffect(() => {
    // The initial fragment can be resolved only after the lazy landing route mounts.
    const section = document.getElementById(window.location.hash.slice(1))
    if (section?.matches('.landing-content section[id]')) section.scrollIntoView()
  }, [])

  return (
    <>
      <HeroSection />
      <BenefitsStrip />
      <FeaturesSection />
      <WorkflowSection />
      <div className="landing-pair landing-trust">
        <WhyChooseSection />
        <SecuritySection />
      </div>
      <div className="landing-pair landing-plans">
        <PricingSection />
        <FAQSection />
      </div>
      <FinalCTASection />
    </>
  )
}

import { useFeedback } from '@/stores/feedbackStore'
import { useEffect, useState, type RefObject } from 'react'

function supportsWebGL2() {
  try {
    const canvas = document.createElement('canvas')
    const context = canvas.getContext('webgl2', { powerPreference: 'low-power' })
    if (!context) return false
    context.getExtension('WEBGL_lose_context')?.loseContext()
    return true
  } catch {
    return false
  }
}

export function useHeroScene(stage: RefObject<HTMLElement | null>) {
  const reduced = useFeedback((state) => state.reducedMotion)
  const [near, setNear] = useState(false)
  const [active, setActive] = useState(false)
  const [allowed, setAllowed] = useState(false)
  const [supported, setSupported] = useState<boolean | null>(null)

  useEffect(() => {
    const node = stage.current
    if (!node || typeof IntersectionObserver === 'undefined') return

    const preference = window.matchMedia('(min-width: 64rem) and (prefers-reduced-motion: no-preference)')
    let visible = false
    let eligible = false

    const updatePolicy = () => {
      setAllowed(preference.matches)
    }
    const updateActivity = () => {
      const tabVisible = document.visibilityState === 'visible'
      setNear(eligible && tabVisible)
      setActive(visible && tabVisible)
    }
    const preload = new IntersectionObserver(([entry]) => {
      eligible = entry.isIntersecting
      updateActivity()
    }, { rootMargin: '160px 0px' })
    const inView = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting && entry.intersectionRatio >= 0.08
      updateActivity()
    }, { threshold: [0, 0.08] })

    updatePolicy()
    preload.observe(node)
    inView.observe(node)
    preference.addEventListener('change', updatePolicy)
    document.addEventListener('visibilitychange', updateActivity)
    return () => {
      preload.disconnect()
      inView.disconnect()
      preference.removeEventListener('change', updatePolicy)
      document.removeEventListener('visibilitychange', updateActivity)
    }
  }, [stage])

  // Initializing a temporary context is only necessary for an eligible visitor.
  useEffect(() => {
    if (reduced || !allowed || !near || supported !== null) return
    const scheduled = window.setTimeout(() => setSupported(supportsWebGL2()), 0)
    return () => window.clearTimeout(scheduled)
  }, [allowed, near, supported, reduced])

  return { allowed: !reduced && allowed && supported === true, near, active }
}

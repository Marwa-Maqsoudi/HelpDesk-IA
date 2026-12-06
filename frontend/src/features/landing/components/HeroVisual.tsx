import { Component, lazy, Suspense, useCallback, useRef, useState, type ReactNode } from 'react'
import { BookOpen, ScanLine, ShieldCheck, Ticket } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { FloatingFeatureCard } from '@/features/landing/components/FloatingFeatureCard'
import { HeroStaticFallback } from '@/features/landing/components/HeroStaticFallback'
import { useHeroScene } from '@/features/landing/hooks/useHeroScene'
import { useThemeStore } from '@/stores/themeStore'
import './hero-visual.css'

const HeroScene = lazy(() => import('./HeroScene').then((module) => ({ default: module.HeroScene })))

const features = [
  { key: 'ticket', icon: Ticket },
  { key: 'classification', icon: ScanLine },
  { key: 'knowledge', icon: BookOpen },
  { key: 'review', icon: ShieldCheck },
] as const

class SceneBoundary extends Component<{ children: ReactNode; onFailure: () => void }, { failed: boolean }> {
  state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  componentDidCatch() {
    this.props.onFailure()
  }

  render() {
    return this.state.failed ? null : this.props.children
  }
}

export function HeroVisual() {
  const { t } = useTranslation('landing')
  const stage = useRef<HTMLElement>(null)
  const pointer = useRef({ x: 0, y: 0 })
  const theme = useThemeStore((state) => state.theme)
  const { allowed, near, active } = useHeroScene(stage)
  const [failed, setFailed] = useState(false)
  const [ready, setReady] = useState(false)
  const showFallback = useCallback(() => setFailed(true), [])
  const shouldMount = allowed && !failed && (near || ready)
  const renderer = shouldMount && ready ? 'webgl' : 'static'

  return (
    <figure
      ref={stage}
      id="workflow-preview"
      tabIndex={-1}
      aria-labelledby="workflow-preview-caption"
      className="hero-workflow focus-ring"
      data-renderer={renderer}
      data-animated={renderer === 'webgl' && active}
      onPointerMove={(event) => {
        if (event.pointerType !== 'mouse' || renderer !== 'webgl') return
        const bounds = event.currentTarget.getBoundingClientRect()
        pointer.current.x = (event.clientX - bounds.left) / bounds.width * 2 - 1
        pointer.current.y = 1 - (event.clientY - bounds.top) / bounds.height * 2
      }}
      onPointerLeave={() => { pointer.current.x = 0; pointer.current.y = 0 }}
    >
      <figcaption id="workflow-preview-caption" className="hero-caption text-xs font-medium text-muted-foreground">
        {t('hero.workflowCaption')}
      </figcaption>
      <div aria-hidden="true" className="hero-stage-grid" />
      <div aria-hidden="true" className="hero-robot">
        <div className="hero-robot-halo" />
        <div className="hero-static"><HeroStaticFallback /></div>
        {shouldMount && (
          <div className="hero-webgl">
            <SceneBoundary onFailure={showFallback}>
              <Suspense fallback={null}>
                <HeroScene active={active} theme={theme} pointer={pointer} onReady={setReady} onFailure={showFallback} />
              </Suspense>
            </SceneBoundary>
          </div>
        )}
      </div>
      <svg aria-hidden="true" viewBox="0 0 600 500" preserveAspectRatio="none" className="hero-connections">
        <path d="M123 146h55l38 37M480 146h-55l-38 37M123 355h55l38-37m264 37h-55l-38-37" />
        <circle cx="216" cy="183" r="3" /><circle cx="387" cy="183" r="3" />
        <circle cx="216" cy="318" r="3" /><circle cx="387" cy="318" r="3" />
      </svg>
      <ul className="hero-feature-grid">
        {features.map(({ key, icon }) => (
          <FloatingFeatureCard
            key={key}
            className={`hero-card-${key}`}
            icon={icon}
            title={t(`hero.cards.${key}.title`)}
            detail={t(`hero.cards.${key}.detail`)}
          />
        ))}
      </ul>
    </figure>
  )
}

import { useEffect, useRef, type RefObject } from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { RobotModel } from './RobotModel'

type SceneProps = {
  active: boolean
  theme: 'light' | 'dark'
  pointer: RefObject<{ x: number; y: number }>
  onReady: (ready: boolean) => void
  onFailure: () => void
}

function SceneLifecycle({ active, onReady, onFailure }: Pick<SceneProps, 'active' | 'onReady' | 'onFailure'>) {
  const renderer = useThree((state) => state.gl)
  const invalidate = useThree((state) => state.invalidate)
  const scheduled = useRef<number | null>(null)

  useEffect(() => {
    if (!active) return

    const interval = 1000 / 30
    let previous = performance.now()
    let frame: number

    function tick(now: number) {
      const elapsed = now - previous
      if (elapsed >= interval) {
        invalidate()
        previous = now - (elapsed % interval)
      }
      frame = window.requestAnimationFrame(tick)
    }

    invalidate()
    frame = window.requestAnimationFrame(tick)
    return () => window.cancelAnimationFrame(frame)
  }, [active, invalidate])

  useEffect(() => {
    function handleContextLoss(event: Event) {
      event.preventDefault()
      onFailure()
    }

    const canvas = renderer.domElement
    canvas.addEventListener('webglcontextlost', handleContextLoss)
    return () => {
      canvas.removeEventListener('webglcontextlost', handleContextLoss)
      if (scheduled.current !== null) window.cancelAnimationFrame(scheduled.current)
      scheduled.current = null
      onReady(false)
    }
  }, [renderer, onReady, onFailure])

  useFrame(() => {
    if (scheduled.current !== null) return
    scheduled.current = window.requestAnimationFrame(() => {
      if (!renderer.getContext().isContextLost()) onReady(true)
    })
  })

  return null
}

export function HeroScene({ active, theme, pointer, onReady, onFailure }: SceneProps) {
  const dark = theme === 'dark'

  return (
    <Canvas
      frameloop={active ? 'demand' : 'never'}
      dpr={[1, 1.25]}
      camera={{ position: [0.5, 0.36, 6.55], fov: 33, near: 0.1, far: 30 }}
      gl={{ alpha: true, antialias: true, powerPreference: 'low-power' }}
    >
      <hemisphereLight args={['#eaf4ff', dark ? '#495b8c' : '#8194bb', dark ? 1.72 : 1.94]} />
      <directionalLight position={[-3, 5, 5]} color="#ffffff" intensity={dark ? 2.10 : 2.32} />
      <directionalLight position={[3, 2, -4]} color={dark ? '#ff637e' : '#8caef4'} intensity={dark ? 1.27 : 0.91} />
      <directionalLight position={[1, -2, 3]} color="#b6cbff" intensity={0.45} />
      <group position={[0, 0.08, 0]}>
        <RobotModel pointer={pointer} />
      </group>
      <SceneLifecycle active={active} onReady={onReady} onFailure={onFailure} />
    </Canvas>
  )
}

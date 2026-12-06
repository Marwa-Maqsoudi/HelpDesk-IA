import { useRef, type RefObject } from 'react'
import { useFrame } from '@react-three/fiber'
import { RoundedBox } from '@react-three/drei/core/RoundedBox.js'
import { MathUtils, type Group } from 'three'

const shell = '#eef4ff'
const blue = '#2563eb'
const lining = '#253b62'
const glass = '#111d35'

export function RobotModel({ pointer }: { pointer: RefObject<{ x: number; y: number }> }) {
  const body = useRef<Group>(null)
  const head = useRef<Group>(null)
  const eyes = useRef<Group>(null)
  const time = useRef(0)

  useFrame((_, delta) => {
    const step = Math.min(delta, 0.05)
    time.current += step
    const elapsed = time.current
    if (body.current) body.current.position.y = Math.sin(elapsed * 1.35) * 0.075
    if (head.current) {
      head.current.rotation.y = MathUtils.damp(head.current.rotation.y, pointer.current.x * 0.16, 5, step)
      head.current.rotation.x = MathUtils.damp(head.current.rotation.x, -pointer.current.y * 0.09, 5, step)
    }
    if (eyes.current) {
      const phase = (elapsed + 2.8) % 6.7
      eyes.current.scale.y = phase < 0.16 ? 1 - Math.sin(phase / 0.16 * Math.PI) * 0.91 : 1
    }
  })

  return (
    <>
      <mesh position={[0, -1.54, 0]}>
        <cylinderGeometry args={[1.27, 1.18, 0.18, 48]} />
        <meshStandardMaterial color="#a1b4d4" roughness={0.43} metalness={0.25} />
      </mesh>
      <mesh position={[0, -1.44, 0]}>
        <cylinderGeometry args={[1.27, 1.27, 0.035, 48]} />
        <meshStandardMaterial color="#e3edfd" roughness={0.51} />
      </mesh>
      <mesh position={[0, -1.535, 0]} rotation={[Math.PI / 2, 0, 0]}>
        <torusGeometry args={[1.254, 0.014, 6, 48]} />
        <meshStandardMaterial color={blue} emissive="#152f75" emissiveIntensity={0.22} />
      </mesh>

      <mesh position={[0, -1.36, 0]}>
        <cylinderGeometry args={[0.92, 0.98, 0.14, 40]} />
        <meshStandardMaterial color="#406ab8" roughness={0.38} metalness={0.23} />
      </mesh>
      <mesh position={[0, -1.36, 0]} rotation={[Math.PI / 2, 0, 0.25]}>
        <torusGeometry args={[0.966, 0.016, 6, 40, 1.65]} />
        <meshBasicMaterial color="#ff4869" />
      </mesh>

      <group ref={body}>
        <RoundedBox args={[1.10, 0.77, 0.77]} radius={0.23} smoothness={3} position={[0, -0.56, 0]}>
          <meshStandardMaterial color={shell} roughness={0.29} metalness={0.07} />
        </RoundedBox>
        <mesh position={[0, -0.125, 0]}>
          <cylinderGeometry args={[0.23, 0.27, 0.16, 16]} />
          <meshStandardMaterial color={lining} roughness={0.42} />
        </mesh>
        <RoundedBox args={[0.46, 0.20, 0.065]} radius={0.075} smoothness={2} position={[0, -0.55, 0.36]}>
          <meshStandardMaterial color="#b8c9e8" roughness={0.45} />
        </RoundedBox>
        <mesh position={[0, -0.55, 0.400]}>
          <boxGeometry args={[0.24, 0.019, 0.008]} />
          <meshStandardMaterial color={blue} />
        </mesh>
        <mesh position={[0.157, -0.55, 0.398]}>
          <sphereGeometry args={[0.013, 8, 6]} />
          <meshBasicMaterial color="#ff1744" />
        </mesh>

        {[-1, 1].map((side) => (
          <group key={side} position={[side * 0.63, -0.57, -0.02]} rotation={[0, 0, side * 0.24]}>
            <mesh position={[side * 0.02, 0.1, 0]}>
              <sphereGeometry args={[0.19, 16, 10]} />
              <meshStandardMaterial color={lining} roughness={0.51} />
            </mesh>
            <mesh position={[side * 0.04, -0.11, 0.01]}>
              <capsuleGeometry args={[0.16, 0.29, 6, 14]} />
              <meshStandardMaterial color={shell} roughness={0.35} />
            </mesh>
          </group>
        ))}

        <group ref={head} position={[0, 0.40, 0]}>
          <mesh position={[0, 0.12, -0.04]}>
            <torusGeometry args={[0.99, 0.068, 8, 40, Math.PI]} />
            <meshStandardMaterial color={blue} roughness={0.34} metalness={0.15} />
          </mesh>
          <RoundedBox args={[1.99, 1.37, 1.08]} radius={0.42} smoothness={4} position={[0, 0.12, 0]}>
            <meshStandardMaterial color={shell} roughness={0.29} metalness={0.10} />
          </RoundedBox>
          <RoundedBox args={[1.73, 1.04, 0.225]} radius={0.24} smoothness={4} position={[0, 0.11, 0.448]}>
            <meshStandardMaterial color="#364b70" roughness={0.34} metalness={0.24} />
          </RoundedBox>
          <RoundedBox args={[1.62, 0.94, 0.19]} radius={0.209} smoothness={4} position={[0, 0.11, 0.508]}>
            <meshPhysicalMaterial color={glass} roughness={0.27} metalness={0.14} clearcoat={0.46} clearcoatRoughness={0.25} />
          </RoundedBox>
          <RoundedBox args={[1.05, 0.025, 0.012]} radius={0.009} smoothness={2} position={[-0.07, 0.450, 0.607]}>
            <meshBasicMaterial color="#86a9d6" transparent opacity={0.23} depthWrite={false} />
          </RoundedBox>
          <group ref={eyes} position={[0, 0.17, 0.615]}>
            {[-0.33, 0.33].map((x) => (
              <RoundedBox key={x} args={[0.19, 0.14, 0.028]} radius={0.059} smoothness={3} position={[x, 0, 0]}>
                <meshBasicMaterial color="#83d4ff" />
              </RoundedBox>
            ))}
          </group>
          <mesh position={[0, 0.055, 0.611]} rotation={[0, 0, 3.86]}>
            <torusGeometry args={[0.14, 0.013, 6, 16, 1.72]} />
            <meshBasicMaterial color="#8dbdff" />
          </mesh>

          {[-1, 1].map((side) => (
            <group key={side} position={[side * 0.94, 0.106, 0.045]} rotation={[0, 0, Math.PI / 2]}>
              <mesh>
                <cylinderGeometry args={[0.29, 0.29, 0.20, 24]} />
                <meshStandardMaterial color={lining} roughness={0.42} />
              </mesh>
              <mesh position={[0, -side * 0.15, 0]}>
                <cylinderGeometry args={[0.26, 0.24, 0.15, 24]} />
                <meshStandardMaterial color={blue} roughness={0.34} metalness={0.19} />
              </mesh>
              <mesh position={[0, -side * 0.23, 0]}>
                <cylinderGeometry args={[0.105, 0.105, 0.018, 18]} />
                <meshStandardMaterial color="#699dff" roughness={0.48} />
              </mesh>
            </group>
          ))}
          <mesh position={[0.90, -0.20, 0.48]} rotation={[0.82, 0, -0.52]}>
            <capsuleGeometry args={[0.028, 0.38, 4, 8]} />
            <meshStandardMaterial color={lining} roughness={0.4} />
          </mesh>
          <RoundedBox args={[0.17, 0.071, 0.064]} radius={0.028} smoothness={2} position={[0.80, -0.32, 0.62]}>
            <meshStandardMaterial color={blue} roughness={0.44} />
          </RoundedBox>
          <mesh position={[0.70, -0.18, 0.588]}>
            <sphereGeometry args={[0.022, 8, 6]} />
            <meshBasicMaterial color="#ff1744" />
          </mesh>
        </group>
      </group>
    </>
  )
}

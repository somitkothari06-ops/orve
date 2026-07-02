import { useRef } from 'react'
import { useFrame } from '@react-three/fiber'
import * as THREE from 'three'

const CLOUD_MAT = new THREE.MeshStandardMaterial({
  color: '#f0f8ff',
  roughness: 1.0,
  metalness: 0,
  envMapIntensity: 0,
})

// 9 clouds at varying heights — positioned to frame the opening coin (y=22) and park below
const CLOUD_DEFS = [
  { pos: [-22, 29, -4],  s: 3.0, speed: 0.32, phase: 0.0,  amp: 7 },
  { pos: [18,  31, -10], s: 2.5, speed: 0.26, phase: 1.4,  amp: 8 },
  { pos: [30,  27, 5],   s: 2.0, speed: 0.44, phase: 2.6,  amp: 5 },
  { pos: [-34, 34, 12],  s: 3.6, speed: 0.20, phase: 0.9,  amp: 9 },
  { pos: [6,   30, -28], s: 2.3, speed: 0.36, phase: 3.2,  amp: 6 },
  { pos: [-14, 28, 8],   s: 1.9, speed: 0.28, phase: 1.9,  amp: 5 },
  { pos: [38,  32, -9],  s: 2.9, speed: 0.23, phase: 2.3,  amp: 7 },
  { pos: [-28, 29, -20], s: 2.3, speed: 0.31, phase: 4.1,  amp: 6 },
  { pos: [2,   35, -1],  s: 2.8, speed: 0.16, phase: 5.2,  amp: 10 },
]

export function CloudSystem() {
  const refs = useRef([])

  useFrame(({ clock }) => {
    const t = clock.elapsedTime
    CLOUD_DEFS.forEach((def, i) => {
      if (!refs.current[i]) return
      refs.current[i].position.x = def.pos[0] + Math.sin(t * def.speed + def.phase) * def.amp
      // Subtle vertical bob
      refs.current[i].position.y = def.pos[1] + Math.sin(t * def.speed * 0.4 + def.phase + 1.1) * 0.8
    })
  })

  return (
    <>
      {CLOUD_DEFS.map((def, i) => {
        const s = def.s
        return (
          <group key={i} ref={el => refs.current[i] = el} position={def.pos}>
            {/* Core body */}
            <mesh material={CLOUD_MAT}>
              <sphereGeometry args={[s, 7, 5]} />
            </mesh>
            {/* Right lobe */}
            <mesh position={[s * 1.38, s * 0.08, s * 0.12]} material={CLOUD_MAT}>
              <sphereGeometry args={[s * 0.76, 6, 5]} />
            </mesh>
            {/* Left lobe */}
            <mesh position={[-s * 1.28, s * 0.04, -s * 0.10]} material={CLOUD_MAT}>
              <sphereGeometry args={[s * 0.70, 6, 5]} />
            </mesh>
            {/* Top-right puff */}
            <mesh position={[s * 0.35, s * 0.82, s * 0.08]} material={CLOUD_MAT}>
              <sphereGeometry args={[s * 0.62, 6, 5]} />
            </mesh>
            {/* Top-left puff */}
            <mesh position={[-s * 0.52, s * 0.70, -s * 0.08]} material={CLOUD_MAT}>
              <sphereGeometry args={[s * 0.56, 6, 5]} />
            </mesh>
          </group>
        )
      })}
    </>
  )
}

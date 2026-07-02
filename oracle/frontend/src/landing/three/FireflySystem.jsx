import { useRef, useMemo } from 'react'
import { useFrame } from '@react-three/fiber'
import * as THREE from 'three'
import { pathCurve } from './PathSystem'

const COUNT = 240
const SPREAD = 50

function randomNearPath() {
  const t = Math.random()
  const pt = pathCurve.getPoint(t)
  return [
    pt.x + (Math.random() - 0.5) * SPREAD,
    0.3 + Math.random() * 1.8,
    pt.z + (Math.random() - 0.5) * SPREAD,
  ]
}

export function FireflySystem() {
  const meshRef = useRef()
  const phases = useMemo(() => Float32Array.from({ length: COUNT }, () => Math.random() * Math.PI * 2), [])

  const positions = useMemo(() => {
    const arr = new Float32Array(COUNT * 3)
    for (let i = 0; i < COUNT; i++) {
      const p = randomNearPath()
      arr[i * 3] = p[0]
      arr[i * 3 + 1] = p[1]
      arr[i * 3 + 2] = p[2]
    }
    return arr
  }, [])

  const sizes = useMemo(() => Float32Array.from({ length: COUNT }, () => 0.08 + Math.random() * 0.12), [])

  const geo = useMemo(() => {
    const g = new THREE.BufferGeometry()
    g.setAttribute('position', new THREE.BufferAttribute(positions, 3))
    g.setAttribute('size', new THREE.BufferAttribute(sizes, 1))
    return g
  }, [positions, sizes])

  const origins = useMemo(() => positions.slice(), [positions])

  useFrame(({ clock }) => {
    if (!meshRef.current) return
    const t = clock.elapsedTime
    const pos = meshRef.current.geometry.attributes.position.array
    for (let i = 0; i < COUNT; i++) {
      const phase = phases[i]
      const base = i * 3
      pos[base]     = origins[base]     + Math.sin(t * 0.3 + phase) * 0.5
      pos[base + 1] = origins[base + 1] + Math.sin(t * 0.6 + phase * 0.7) * 0.4
      pos[base + 2] = origins[base + 2] + Math.cos(t * 0.4 + phase * 1.3) * 0.5
    }
    meshRef.current.geometry.attributes.position.needsUpdate = true
    meshRef.current.material.opacity = 0.5 + Math.sin(t * 1.2) * 0.3
  })

  return (
    <points ref={meshRef} geometry={geo} frustumCulled={false}>
      <pointsMaterial
        color="#ffee88"
        size={0.35}
        transparent
        opacity={0.7}
        blending={THREE.AdditiveBlending}
        depthWrite={false}
        sizeAttenuation
      />
    </points>
  )
}

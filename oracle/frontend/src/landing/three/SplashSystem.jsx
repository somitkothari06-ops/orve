import { useRef, useMemo } from 'react'
import { useFrame } from '@react-three/fiber'
import * as THREE from 'three'

const BURST_COUNT = 1400
const DRIP_COUNT = 600
const GRAVITY = -6.5
const SPLASH_DURATION = 3.5
const DRIP_START = 0.8

export function SplashSystem({ active = false, position = [0, 0, -48] }) {
  const burstRef = useRef()
  const dripRef = useRef()
  const timerRef = useRef(0)
  const startedRef = useRef(false)

  // Burst particles: each has velocity, life
  const burst = useMemo(() => {
    const pos = new Float32Array(BURST_COUNT * 3)
    const vel = new Float32Array(BURST_COUNT * 3)
    const life = new Float32Array(BURST_COUNT)
    const sizes = new Float32Array(BURST_COUNT)
    for (let i = 0; i < BURST_COUNT; i++) {
      const theta = Math.random() * Math.PI * 2
      const phi = Math.random() * Math.PI * 0.45
      const speed = 3 + Math.random() * 10
      vel[i * 3] = Math.sin(phi) * Math.cos(theta) * speed
      vel[i * 3 + 1] = Math.cos(phi) * speed * 1.5
      vel[i * 3 + 2] = Math.sin(phi) * Math.sin(theta) * speed
      life[i] = 0.8 + Math.random() * 1.2
      sizes[i] = 0.2 + Math.random() * 0.5
    }
    const geo = new THREE.BufferGeometry()
    geo.setAttribute('position', new THREE.BufferAttribute(pos, 3))
    geo.setAttribute('size', new THREE.BufferAttribute(sizes, 1))
    return { geo, vel, life }
  }, [])

  // Drip particles
  const drip = useMemo(() => {
    const pos = new Float32Array(DRIP_COUNT * 3)
    const vel = new Float32Array(DRIP_COUNT * 3)
    const sizes = new Float32Array(DRIP_COUNT)
    for (let i = 0; i < DRIP_COUNT; i++) {
      const theta = Math.random() * Math.PI * 2
      const r = 0.5 + Math.random() * 2.5
      pos[i * 3] = Math.cos(theta) * r
      pos[i * 3 + 1] = 1 + Math.random() * 2
      pos[i * 3 + 2] = Math.sin(theta) * r
      vel[i * 3] = Math.cos(theta) * (0.1 + Math.random() * 0.2)
      vel[i * 3 + 1] = -(0.3 + Math.random() * 0.8)
      vel[i * 3 + 2] = Math.sin(theta) * (0.1 + Math.random() * 0.2)
      sizes[i] = 0.04 + Math.random() * 0.08
    }
    const geo = new THREE.BufferGeometry()
    geo.setAttribute('position', new THREE.BufferAttribute(pos, 3))
    geo.setAttribute('size', new THREE.BufferAttribute(sizes, 1))
    return { geo, vel }
  }, [])

  useFrame(({ clock }, delta) => {
    const dt = Math.min(delta, 0.03)

    if (active) {
      if (!startedRef.current) {
        startedRef.current = true
        timerRef.current = 0
      }
      timerRef.current += dt
    } else {
      startedRef.current = false
      timerRef.current = 0
    }

    const t = timerRef.current

    // ── Burst particles ──
    if (burstRef.current) {
      const pos = burstRef.current.geometry.attributes.position.array
      const sz = burstRef.current.geometry.attributes.size.array
      const burstActive = t > 0 && t < SPLASH_DURATION

      for (let i = 0; i < BURST_COUNT; i++) {
        if (!burstActive) {
          pos[i * 3] = 0; pos[i * 3 + 1] = -100; pos[i * 3 + 2] = 0
          continue
        }
        const age = t
        const pLife = burst.life[i]
        const fade = Math.max(0, 1 - age / pLife)
        pos[i * 3] += burst.vel[i * 3] * dt * fade
        pos[i * 3 + 1] += burst.vel[i * 3 + 1] * dt * fade + GRAVITY * dt * age * 0.3
        pos[i * 3 + 2] += burst.vel[i * 3 + 2] * dt * fade
        // Ground clamp
        if (pos[i * 3 + 1] < 0) pos[i * 3 + 1] = 0
        // Fade size
        sz[i] = (0.15 + Math.random() * 0.01) * fade
      }
      burstRef.current.geometry.attributes.position.needsUpdate = true
      burstRef.current.geometry.attributes.size.needsUpdate = true

      // Opacity based on phase
      const burstOpacity = burstActive
        ? Math.min(1, t * 8) * (1 - Math.max(0, t - 1.5) / (SPLASH_DURATION - 1.5))
        : 0
      burstRef.current.material.opacity = Math.max(0, burstOpacity)
    }

    // ── Drip particles ──
    if (dripRef.current) {
      const pos = dripRef.current.geometry.attributes.position.array
      const sz = dripRef.current.geometry.attributes.size.array
      const dripActive = t > DRIP_START

      for (let i = 0; i < DRIP_COUNT; i++) {
        if (!dripActive) {
          pos[i * 3] = 0; pos[i * 3 + 1] = -100; pos[i * 3 + 2] = 0
          continue
        }
        const dripAge = t - DRIP_START
        const fade = Math.max(0, 1 - dripAge / 1.5)
        pos[i * 3] += drip.vel[i * 3] * dt
        pos[i * 3 + 1] += drip.vel[i * 3 + 1] * dt + GRAVITY * dt * 0.5
        pos[i * 3 + 2] += drip.vel[i * 3 + 2] * dt
        if (pos[i * 3 + 1] < 0) {
          pos[i * 3 + 1] = 0
          pos[i * 3 + 2] += Math.sin(t * 4 + i) * dt * 0.02
        }
        sz[i] *= 0.998
      }
      dripRef.current.geometry.attributes.position.needsUpdate = true
      dripRef.current.geometry.attributes.size.needsUpdate = true

      const dripOpacity = dripActive ? Math.min(1, (t - DRIP_START) * 5) * (1 - Math.max(0, t - 2) / 1.5) : 0
      dripRef.current.material.opacity = Math.max(0, dripOpacity)
    }
  })

  return (
    <group position={position}>
      <points ref={burstRef} geometry={burst.geo} frustumCulled={false}>
        <pointsMaterial
          color="#b8e8ff"
          size={0.35}
          transparent
          opacity={0}
          blending={THREE.AdditiveBlending}
          depthWrite={false}
          sizeAttenuation
        />
      </points>
      <points ref={dripRef} geometry={drip.geo} frustumCulled={false}>
        <pointsMaterial
          color="#c8f0ff"
          size={0.08}
          transparent
          opacity={0}
          blending={THREE.AdditiveBlending}
          depthWrite={false}
          sizeAttenuation
        />
      </points>
    </group>
  )
}

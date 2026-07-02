import { useRef, useMemo } from 'react'
import { useFrame } from '@react-three/fiber'
import * as THREE from 'three'

// ─── Materials ────────────────────────────────────────────────────────────────
const STONE_LIGHT = new THREE.MeshStandardMaterial({ color: '#c8b89a', roughness: 0.90, metalness: 0.02 })
const STONE_DARK  = new THREE.MeshStandardMaterial({ color: '#9a8870', roughness: 0.92, metalness: 0.02 })
const STONE_MID   = new THREE.MeshStandardMaterial({ color: '#b0a080', roughness: 0.88, metalness: 0.02 })

const WATER_ARC_MAT = new THREE.MeshStandardMaterial({
  color: '#90e0ff', roughness: 0.04, metalness: 0.15,
  transparent: true, opacity: 0.72, depthWrite: false,
})
const WATER_SURF_MAT = new THREE.MeshStandardMaterial({
  color: '#5ec8e8', roughness: 0.06, metalness: 0.20,
  transparent: true, opacity: 0.80,
})

// ─── Water arc geometry — parabolic tube from spout to basin ─────────────────
function makeUpperArcGeo(angle, startR, startH, endR, endH, peak) {
  const pts = []
  for (let i = 0; i <= 16; i++) {
    const tt = i / 16
    const r = startR + (endR - startR) * tt
    const h = startH + (endH - startH) * tt + Math.sin(tt * Math.PI) * peak
    pts.push(new THREE.Vector3(Math.cos(angle) * r, h, Math.sin(angle) * r))
  }
  return new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 16, 0.020, 6, false)
}

function makeLowerArcGeo(angle, startR, startH, endR, endH) {
  const pts = []
  for (let i = 0; i <= 10; i++) {
    const tt = i / 10
    const r = startR + (endR - startR) * tt
    const h = startH + (endH - startH) * tt + Math.sin(tt * Math.PI) * 0.22
    pts.push(new THREE.Vector3(Math.cos(angle) * r, h, Math.sin(angle) * r))
  }
  return new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 10, 0.015, 5, false)
}

// ─── Animated water ripple ────────────────────────────────────────────────────
const RIPPLE_VERT = /* glsl */`
varying vec2 vUv;
void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }
`
const RIPPLE_FRAG = /* glsl */`
uniform float uTime;
varying vec2 vUv;
void main() {
  vec2 c = vUv - 0.5;
  float d = length(c);
  float ripple = sin(d * 28.0 - uTime * 5.0) * 0.5 + 0.5;
  float fade   = smoothstep(0.50, 0.06, d);
  vec3 col = mix(vec3(0.12,0.52,0.80), vec3(0.56,0.88,1.00), ripple * 0.65);
  gl_FragColor = vec4(col, 0.82 * fade);
}
`

const N_JET = 140

export function Fountain({ position = [0, 0, -30] }) {
  const ptsRef    = useRef()
  const rippleMat = useMemo(() => new THREE.ShaderMaterial({
    vertexShader: RIPPLE_VERT, fragmentShader: RIPPLE_FRAG,
    uniforms: { uTime: { value: 0 } },
    transparent: true, depthWrite: false, side: THREE.DoubleSide,
  }), [])

  const { positions, initVels, phases } = useMemo(() => {
    const pos = new Float32Array(N_JET * 3)
    const pha = new Float32Array(N_JET)
    const vel = []
    for (let i = 0; i < N_JET; i++) {
      const a = Math.random() * Math.PI * 2
      const s = 0.06 + Math.random() * 0.18
      vel.push({ vx: Math.cos(a) * s, vy: 2.5 + Math.random() * 0.8, vz: Math.sin(a) * s })
      pha[i] = Math.random()
    }
    return { positions: pos, initVels: vel, phases: pha }
  }, [])

  // 10 upper arcs: bowl rim → outer basin
  const upperArcGeos = useMemo(() =>
    Array.from({ length: 10 }, (_, i) =>
      makeUpperArcGeo((i / 10) * Math.PI * 2, 0.78, 2.50, 2.85, 0.22, 0.90)
    ), [])

  // 8 lower arcs: first tier rim → outer basin
  const lowerArcGeos = useMemo(() =>
    Array.from({ length: 8 }, (_, i) =>
      makeLowerArcGeo((i / 8) * Math.PI * 2 + Math.PI / 8, 1.65, 0.96, 3.00, 0.20)
    ), [])

  useFrame(({ clock }) => {
    rippleMat.uniforms.uTime.value = clock.elapsedTime
    if (!ptsRef.current) return
    const t = clock.elapsedTime
    const arr = ptsRef.current.geometry.attributes.position.array
    for (let i = 0; i < N_JET; i++) {
      const p = ((t * 0.65 + phases[i]) % 1)
      const { vx, vy, vz } = initVels[i]
      arr[i * 3    ] = vx * p * 2.0
      arr[i * 3 + 1] = Math.max(0, vy * p * 1.8 - 9.0 * p * p * 1.8)
      arr[i * 3 + 2] = vz * p * 2.0
    }
    ptsRef.current.geometry.attributes.position.needsUpdate = true
  })

  return (
    <group position={position} scale={0.82}>
      {/* ── Outer basin ─────────────────────────────────────────────────── */}
      {/* Floor disc */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} receiveShadow material={STONE_DARK}>
        <circleGeometry args={[3.40, 64]} />
      </mesh>
      {/* Animated water surface */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.04, 0]} material={rippleMat}>
        <circleGeometry args={[3.16, 64]} />
      </mesh>
      {/* Basin inner wall — open cylinder, 64 segments = always a perfect circle */}
      <mesh position={[0, 0.28, 0]} material={STONE_LIGHT} castShadow receiveShadow>
        <cylinderGeometry args={[3.40, 3.40, 0.56, 64, 1, true]} />
      </mesh>
      {/* Rim top flat ledge */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.56, 0]} material={STONE_MID} receiveShadow>
        <ringGeometry args={[3.12, 3.72, 64]} />
      </mesh>
      {/* Rim outer face — gives the ledge thickness */}
      <mesh position={[0, 0.42, 0]} material={STONE_LIGHT} castShadow>
        <cylinderGeometry args={[3.72, 3.72, 0.28, 64, 1, true]} />
      </mesh>

      {/* ── First tier ──────────────────────────────────────────────────── */}
      <mesh position={[0, 0.56, 0]} material={STONE_MID} castShadow receiveShadow>
        <cylinderGeometry args={[1.80, 1.95, 0.50, 48]} />
      </mesh>
      {/* Tier rim — radialSegments=12 (tube cross-section), tubularSegments=64 (ring shape) */}
      <mesh position={[0, 0.84, 0]} material={STONE_LIGHT} castShadow>
        <torusGeometry args={[1.80, 0.18, 12, 64]} />
      </mesh>
      {/* Water on tier */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.80, 0]} material={WATER_SURF_MAT}>
        <circleGeometry args={[1.64, 48]} />
      </mesh>

      {/* ── Central column ──────────────────────────────────────────────── */}
      <mesh position={[0, 1.52, 0]} material={STONE_MID} castShadow>
        <cylinderGeometry args={[0.18, 0.30, 1.36, 16]} />
      </mesh>
      {/* Decorative band */}
      <mesh position={[0, 1.60, 0]} material={STONE_LIGHT}>
        <torusGeometry args={[0.28, 0.06, 12, 24]} />
      </mesh>

      {/* ── Upper bowl ──────────────────────────────────────────────────── */}
      <mesh position={[0, 2.36, 0]} rotation={[Math.PI, 0, 0]} material={STONE_DARK} castShadow>
        <sphereGeometry args={[0.86, 24, 12, 0, Math.PI * 2, 0, Math.PI * 0.52]} />
      </mesh>
      {/* Bowl rim */}
      <mesh position={[0, 2.40, 0]} material={STONE_LIGHT} castShadow>
        <torusGeometry args={[0.84, 0.10, 12, 48]} />
      </mesh>
      {/* Bowl water */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 2.34, 0]} material={WATER_SURF_MAT}>
        <circleGeometry args={[0.74, 32]} />
      </mesh>
      {/* Finial spout */}
      <mesh position={[0, 2.64, 0]} material={STONE_MID}>
        <cylinderGeometry args={[0.044, 0.082, 0.32, 12]} />
      </mesh>
      <mesh position={[0, 2.82, 0]} material={STONE_LIGHT}>
        <sphereGeometry args={[0.078, 8, 7]} />
      </mesh>

      {/* ── Water arcs ──────────────────────────────────────────────────── */}
      {upperArcGeos.map((geo, i) => (
        <mesh key={`ua${i}`} geometry={geo} material={WATER_ARC_MAT} />
      ))}
      {lowerArcGeos.map((geo, i) => (
        <mesh key={`la${i}`} geometry={geo} material={WATER_ARC_MAT} />
      ))}

      {/* ── Jet particles from finial spout ─────────────────────────────── */}
      <points ref={ptsRef} position={[0, 2.64, 0]}>
        <bufferGeometry>
          <bufferAttribute attach="attributes-position" args={[positions, 3]} count={N_JET} />
        </bufferGeometry>
        <pointsMaterial color="#c8f0ff" size={0.042} transparent opacity={0.88} sizeAttenuation depthWrite={false} />
      </points>

      <pointLight color="#5cd8ff" intensity={3.5} distance={8} decay={2} position={[0, 0.8, 0]} />
      <pointLight color="#a0e8ff" intensity={1.5} distance={4} decay={2} position={[0, 2.5, 0]} />
    </group>
  )
}

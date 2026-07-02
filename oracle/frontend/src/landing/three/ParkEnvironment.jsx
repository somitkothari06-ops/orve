import { useMemo, useRef } from 'react'
import { useFrame } from '@react-three/fiber'
import * as THREE from 'three'
import { GrassField } from './GrassSystem'
import { buildPathGeometry, pathCurve, FEATURE_STOPS } from './PathSystem'
import { Fountain } from './FountainSystem'
import { FountainModel } from './FountainModel'
import { FireflySystem } from './FireflySystem'
import { Gazebo } from './Gazebo'

// ─── Ground — rich green turf to match grass blades ──────────────────────────
const SOIL_MAT = new THREE.MeshStandardMaterial({ color: '#1e4a0a', roughness: 0.94, emissive: '#0a1e04', emissiveIntensity: 0.08 })

function makeConcreteTex() {
  const s = 256
  const c = document.createElement('canvas')
  c.width = c.height = s
  const ctx = c.getContext('2d')
  ctx.fillStyle = '#d8c9a0'
  ctx.fillRect(0, 0, s, s)
  for (let i = 0; i < 6000; i++) {
    const x = Math.random() * s
    const y = Math.random() * s
    const r = 120 + Math.random() * 60
    const g = 110 + Math.random() * 50
    const bv = 80 + Math.random() * 40
    ctx.fillStyle = `rgba(${r},${g},${bv},${Math.random() * 0.35})`
    ctx.fillRect(x, y, Math.random() * 4 + 1, Math.random() * 4 + 1)
  }
  const tex = new THREE.CanvasTexture(c)
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping
  tex.repeat.set(14, 1)
  return tex
}

// ─── Tree materials — 7 palette variants (3 green, 3 autumn, 1 pink)
const TREE_MATS = [
  // Forest green
  [new THREE.MeshStandardMaterial({ color: '#1a5c1a', roughness: 0.72, emissive: '#0a1a04', emissiveIntensity: 0.12 }),
   new THREE.MeshStandardMaterial({ color: '#2e8a28', roughness: 0.68, emissive: '#102210', emissiveIntensity: 0.10 }),
   new THREE.MeshStandardMaterial({ color: '#52c840', roughness: 0.62, emissive: '#1a3c10', emissiveIntensity: 0.18 })],
  // Emerald
  [new THREE.MeshStandardMaterial({ color: '#1a5240', roughness: 0.72, emissive: '#041412', emissiveIntensity: 0.12 }),
   new THREE.MeshStandardMaterial({ color: '#288a5a', roughness: 0.68, emissive: '#0a2218', emissiveIntensity: 0.10 }),
   new THREE.MeshStandardMaterial({ color: '#40c472', roughness: 0.62, emissive: '#103820', emissiveIntensity: 0.18 })],
  // Lime / yellow-green
  [new THREE.MeshStandardMaterial({ color: '#3a6010', roughness: 0.72, emissive: '#0e1a04', emissiveIntensity: 0.12 }),
   new THREE.MeshStandardMaterial({ color: '#5a9020', roughness: 0.68, emissive: '#162808', emissiveIntensity: 0.14 }),
   new THREE.MeshStandardMaterial({ color: '#80c832', roughness: 0.58, emissive: '#243a0a', emissiveIntensity: 0.22 })],
  // Autumn red
  [new THREE.MeshStandardMaterial({ color: '#5c1a0a', roughness: 0.72, emissive: '#1a0804', emissiveIntensity: 0.12 }),
   new THREE.MeshStandardMaterial({ color: '#8a2a18', roughness: 0.68, emissive: '#220e08', emissiveIntensity: 0.10 }),
   new THREE.MeshStandardMaterial({ color: '#c84028', roughness: 0.62, emissive: '#3c1810', emissiveIntensity: 0.18 })],
  // Autumn orange
  [new THREE.MeshStandardMaterial({ color: '#5c3a0a', roughness: 0.72, emissive: '#1a1004', emissiveIntensity: 0.12 }),
   new THREE.MeshStandardMaterial({ color: '#8a5a18', roughness: 0.68, emissive: '#221808', emissiveIntensity: 0.10 }),
   new THREE.MeshStandardMaterial({ color: '#c88028', roughness: 0.62, emissive: '#382410', emissiveIntensity: 0.18 })],
  // Autumn gold
  [new THREE.MeshStandardMaterial({ color: '#5c4a0a', roughness: 0.72, emissive: '#1a1404', emissiveIntensity: 0.12 }),
   new THREE.MeshStandardMaterial({ color: '#8a7218', roughness: 0.68, emissive: '#221e08', emissiveIntensity: 0.10 }),
   new THREE.MeshStandardMaterial({ color: '#c8a828', roughness: 0.58, emissive: '#382e0a', emissiveIntensity: 0.22 })],
  // Sakura pink
  [new THREE.MeshStandardMaterial({ color: '#5c2a3a', roughness: 0.72, emissive: '#1a0e12', emissiveIntensity: 0.10 }),
   new THREE.MeshStandardMaterial({ color: '#d85a7a', roughness: 0.62, emissive: '#3a1a24', emissiveIntensity: 0.15 }),
   new THREE.MeshStandardMaterial({ color: '#f08aaa', roughness: 0.54, emissive: '#5a2a3c', emissiveIntensity: 0.22 })],
]

const TRUNK_MAT = new THREE.MeshStandardMaterial({ color: '#5c3d1e', roughness: 0.92 })

// ─── Natural Tree — accepts treeRef for sway animation ────────────────────────
function NaturalTree({ position, s = 1, v = 0, treeRef }) {
  const mats   = TREE_MATS[v % TREE_MATS.length]
  const trunkH = (1.1 + (v * 0.17 % 0.5)) * s
  const crown  = trunkH + 0.2

  return (
    <group ref={treeRef} position={position}>
      {/* Trunk */}
      <mesh position={[0, trunkH / 2, 0]} material={TRUNK_MAT} castShadow>
        <cylinderGeometry args={[0.12 * s, 0.22 * s, trunkH, 8]} />
      </mesh>
      {/* Main canopy body */}
      <mesh position={[0, crown + s * 0.80, 0]} material={mats[1]} castShadow>
        <sphereGeometry args={[s * 1.55, 10, 8]} />
      </mesh>
      {/* Upper highlight sphere — brightest, catches skylight */}
      <mesh position={[s * 0.28, crown + s * 1.38, -s * 0.18]} material={mats[2]} castShadow>
        <sphereGeometry args={[s * 1.05, 9, 7]} />
      </mesh>
      {/* Lower shadow sphere — darkest */}
      <mesh position={[-s * 0.32, crown + s * 0.38, s * 0.22]} material={mats[0]} castShadow>
        <sphereGeometry args={[s * 1.10, 9, 7]} />
      </mesh>
    </group>
  )
}

// ─── Bush ─────────────────────────────────────────────────────────────────────
const BUSH_MAT_A = new THREE.MeshStandardMaterial({ color: '#2a7020', roughness: 0.8 })
const BUSH_MAT_B = new THREE.MeshStandardMaterial({ color: '#35882a', roughness: 0.8, emissive: '#0a2008', emissiveIntensity: 0.10 })
const BUSH_MAT_C = new THREE.MeshStandardMaterial({ color: '#247018', roughness: 0.8 })

function Bush({ p, s = 0.5 }) {
  return (
    <group position={p}>
      <mesh position={[0, s * 0.55, 0]} material={BUSH_MAT_A}>
        <sphereGeometry args={[s * 0.8, 8, 6]} />
      </mesh>
      <mesh position={[s * 0.5, s * 0.4, s * 0.2]} material={BUSH_MAT_B}>
        <sphereGeometry args={[s * 0.58, 7, 6]} />
      </mesh>
      <mesh position={[-s * 0.4, s * 0.35, -s * 0.25]} material={BUSH_MAT_C}>
        <sphereGeometry args={[s * 0.52, 7, 6]} />
      </mesh>
    </group>
  )
}

// ─── Flower patches — 3 variants ────────────────────────────────────────────
function FlowerPatch({ p, color = '#ff6e9c', count = 7, scale = 1 }) {
  const flowers = useMemo(() =>
    Array.from({ length: count }, (_, i) => ({
      x: (i % 3 - 1) * 0.42 * scale + ((i < 3 ? 0 : 1) - 0.5) * 0.5 * scale,
      z: Math.floor(i / 3) * 0.45 * scale - 0.22 * scale,
      h: (0.28 + (i % 2) * 0.14) * scale,
    })),
  [count, scale])

  return (
    <group position={p}>
      {flowers.map((f, i) => (
        <group key={i} position={[f.x, 0, f.z]}>
          <mesh position={[0, f.h / 2, 0]}>
            <cylinderGeometry args={[0.016 * scale, 0.016 * scale, f.h, 4]} />
            <meshStandardMaterial color="#4a8c20" />
          </mesh>
          <mesh position={[0, f.h + 0.07 * scale, 0]}>
            <sphereGeometry args={[0.075 * scale, 7, 6]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.35} />
          </mesh>
        </group>
      ))}
    </group>
  )
}

function DaisyPatch({ p, color = '#ffffff', count = 5, scale = 1 }) {
  const flowers = useMemo(() =>
    Array.from({ length: count }, (_, i) => ({
      x: ((i % 2 - 0.5) * 0.6 + ((i < 2 ? 0 : 1) - 0.5) * 0.3) * scale,
      z: (Math.floor(i / 2) * 0.5 - 0.25) * scale,
      h: (0.6 + (i % 3) * 0.12) * scale,
    })),
  [count, scale])

  return (
    <group position={p}>
      {flowers.map((f, i) => (
        <group key={i} position={[f.x, 0, f.z]}>
          <mesh position={[0, f.h / 2, 0]}>
            <cylinderGeometry args={[0.018 * scale, 0.022 * scale, f.h, 5]} />
            <meshStandardMaterial color="#3d7a1c" />
          </mesh>
          {[0, 1, 2, 3, 4, 5].map((p) => {
            const a = (p / 6) * Math.PI * 2
            return (
              <mesh key={p} position={[Math.cos(a) * 0.08 * scale, f.h + 0.04 * scale, Math.sin(a) * 0.08 * scale]} rotation={[0, -a, 0.4]}>
                <planeGeometry args={[0.06 * scale, 0.09 * scale]} />
                <meshStandardMaterial color={color} side={THREE.DoubleSide} />
              </mesh>
            )
          })}
          <mesh position={[0, f.h + 0.04 * scale, 0]}>
            <sphereGeometry args={[0.035 * scale, 6, 5]} />
            <meshStandardMaterial color="#f0d040" emissive="#f0d040" emissiveIntensity={0.2} />
          </mesh>
        </group>
      ))}
    </group>
  )
}

function TulipPatch({ p, color = '#ff4466', count = 4, scale = 1 }) {
  const flowers = useMemo(() =>
    Array.from({ length: count }, (_, i) => ({
      x: (i % 2 - 0.5) * 0.5 * scale,
      z: (Math.floor(i / 2) * 0.5 - 0.25 + (i % 2) * 0.1) * scale,
      h: (0.5 + (i % 2) * 0.15) * scale,
    })),
  [count, scale])

  return (
    <group position={p}>
      {flowers.map((f, i) => (
        <group key={i} position={[f.x, 0, f.z]}>
          <mesh position={[0, f.h / 2, 0]}>
            <cylinderGeometry args={[0.02 * scale, 0.025 * scale, f.h, 5]} />
            <meshStandardMaterial color="#3d7a1c" />
          </mesh>
          <mesh position={[0, f.h + 0.12 * scale, 0]} rotation={[0.1, 0, 0]}>
            <sphereGeometry args={[0.055 * scale, 7, 6, 0, Math.PI * 2, 0, Math.PI * 0.6]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.15} />
          </mesh>
          <mesh position={[0, f.h + 0.08 * scale, 0.035 * scale]}>
            <planeGeometry args={[0.04 * scale, 0.05 * scale]} />
            <meshStandardMaterial color={color} side={THREE.DoubleSide} />
          </mesh>
        </group>
      ))}
    </group>
  )
}

// ─── Park bench ──────────────────────────────────────────────────────────────
const BENCH_WOOD = new THREE.MeshStandardMaterial({ color: '#8b5e3c', roughness: 0.85 })
const BENCH_IRON = new THREE.MeshStandardMaterial({ color: '#3a3a3a', roughness: 0.45, metalness: 0.75 })

function Bench({ p, ry = 0 }) {
  return (
    <group position={p} rotation={[0, ry, 0]}>
      <mesh position={[0, 0.44, 0]} material={BENCH_WOOD}>
        <boxGeometry args={[1.1, 0.07, 0.40]} />
      </mesh>
      <mesh position={[0, 0.70, -0.16]} material={BENCH_WOOD}>
        <boxGeometry args={[1.1, 0.40, 0.06]} />
      </mesh>
      {[-0.46, 0.46].map((x, i) => (
        <mesh key={i} position={[x, 0.22, 0]} material={BENCH_IRON}>
          <cylinderGeometry args={[0.03, 0.03, 0.44, 6]} />
        </mesh>
      ))}
    </group>
  )
}

// ─── Lamp post ────────────────────────────────────────────────────────────────
const LAMP_POLE = new THREE.MeshStandardMaterial({ color: '#2a2a2a', roughness: 0.5, metalness: 0.8 })
const LAMP_GLOW = new THREE.MeshStandardMaterial({
  color: '#fffbe0', emissive: '#ffe080', emissiveIntensity: 4.0, roughness: 0.2,
})

function LampPost({ p }) {
  return (
    <group position={p}>
      <mesh position={[0, 1.6, 0]} material={LAMP_POLE}>
        <cylinderGeometry args={[0.04, 0.06, 3.2, 8]} />
      </mesh>
      <mesh position={[0, 3.3, 0]} material={LAMP_GLOW}>
        <sphereGeometry args={[0.22, 8, 7]} />
      </mesh>
    </group>
  )
}

// ─── Rock / boulder ────────────────────────────────────────────────────────────
const ROCK_MATS = [
  new THREE.MeshStandardMaterial({ color: '#6a6a68', roughness: 0.92 }),
  new THREE.MeshStandardMaterial({ color: '#7a7a76', roughness: 0.90 }),
  new THREE.MeshStandardMaterial({ color: '#5e5e5c', roughness: 0.94 }),
  new THREE.MeshStandardMaterial({ color: '#82807a', roughness: 0.88 }),
]

function Rock({ p, s = 1, v = 0 }) {
  return (
    <mesh position={[p[0], s * 0.15, p[2]]} material={ROCK_MATS[v]} receiveShadow castShadow>
      <dodecahedronGeometry args={[s * 0.35, 0]} />
    </mesh>
  )
}

function generateRocks(count) {
  const rocks = []
  for (let i = 0; i < count * 50 && rocks.length < count; i++) {
    const x = rand(-FIELD * 0.6, FIELD * 0.6)
    const z = rand(-FIELD * 0.5, FIELD * 0.5)
    if (nearPath(x, z, 5)) continue
    if (sq(x) + sq(z + 56) < sq(5)) continue
    let tooClose = false
    for (const r of rocks) {
      if (sq(x - r.p[0]) + sq(z - r.p[2]) < sq(2)) { tooClose = true; break }
    }
    if (tooClose) continue
    rocks.push({ p: [x, 0, z], s: rand(0.3, 0.9), v: Math.floor(rand(0, ROCK_MATS.length)) })
  }
  return rocks
}

// ─── Topiary hedge — box hedge along path ────────────────────────────────────
const HEDGE_MAT = new THREE.MeshStandardMaterial({ color: '#1a6a28', roughness: 0.82, emissive: '#062a0e', emissiveIntensity: 0.15 })

function TopiaryHedge({ p, ry = 0, length = 2 }) {
  return (
    <group position={p} rotation={[0, ry, 0]}>
      <mesh position={[0, 0.6, 0]} material={HEDGE_MAT} receiveShadow castShadow>
        <boxGeometry args={[length, 1.2, 0.7]} />
      </mesh>
      {/* Rounded top */}
      <mesh position={[0, 1.2, 0]} material={HEDGE_MAT} castShadow>
        <boxGeometry args={[length - 0.1, 0.2, 0.6]} />
      </mesh>
    </group>
  )
}

function generateHedges() {
  const hedges = []
  // Place along the path on alternating sides
  for (let i = 0; i < 12; i++) {
    const t = 0.12 + (i / 12) * 0.70
    const pt = pathCurve.getPoint(t)
    const tangent = pathCurve.getTangent(t)
    const right = new THREE.Vector3(-tangent.z, 0, tangent.x).normalize()
    const side = i % 2 === 0 ? 1 : -1
    const offset = 4.2
    const x = pt.x + right.x * offset * side
    const z = pt.z + right.z * offset * side
    const ry = Math.atan2(tangent.x, tangent.z)
    hedges.push({ p: [x, 0, z], ry, length: rand(1.5, 3.0) })
  }
  return hedges
}

// ─── Picnic blanket ────────────────────────────────────────────────────────────
const BLANKET_MAT = new THREE.MeshStandardMaterial({ color: '#d44a6a', roughness: 0.92, side: THREE.DoubleSide })
const BASKET_MAT = new THREE.MeshStandardMaterial({ color: '#b8884a', roughness: 0.85 })
const BASKET_TRIM = new THREE.MeshStandardMaterial({ color: '#c89858', roughness: 0.80 })

function PicnicSet({ p, ry = 0 }) {
  return (
    <group position={p} rotation={[0, ry, 0]}>
      {/* Blanket */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.02, 0]} material={BLANKET_MAT}>
        <planeGeometry args={[1.6, 1.2]} />
      </mesh>
      {/* Basket base */}
      <mesh position={[0.5, 0.15, 0]} material={BASKET_MAT} castShadow>
        <boxGeometry args={[0.4, 0.3, 0.3]} />
      </mesh>
      {/* Basket handle */}
      <mesh position={[0.5, 0.38, 0]} material={BASKET_TRIM}>
        <torusGeometry args={[0.12, 0.03, 6, 8, Math.PI]} />
      </mesh>
      {/* Basket lid */}
      <mesh position={[0.5, 0.30, 0]} material={BASKET_TRIM} castShadow>
        <boxGeometry args={[0.42, 0.04, 0.32]} />
      </mesh>
    </group>
  )
}

function generatePicnics() {
  const spots = []
  for (const b of BENCHES) {
    if (Math.random() > 0.3) continue
    spots.push({
      p: [b.p[0] + rand(-1.5, 1.5), 0, b.p[2] + rand(-1.5, 1.5)],
      ry: rand(0, Math.PI * 2),
    })
  }
  return spots
}

// ─── Feature stop ring (pulsing gold) ─────────────────────────────────────────
function StopRing({ position }) {
  const matRef = useRef()
  useFrame(({ clock }) => {
    if (matRef.current)
      matRef.current.opacity = 0.40 + Math.sin(clock.elapsedTime * 2.6) * 0.22
  })
  return (
    <mesh position={[position[0], 0.06, position[2]]} rotation={[-Math.PI / 2, 0, 0]}>
      <ringGeometry args={[1.85, 2.3, 44]} />
      <meshStandardMaterial
        ref={matRef}
        color="#f5c842"
        emissive="#f5c842"
        emissiveIntensity={0.65}
        transparent
        opacity={0.5}
        side={THREE.DoubleSide}
      />
    </mesh>
  )
}

// ─── Scene layout — full-field park ──────────────────────────────────────
const FIELD = 65

function sq(x) { return x * x }

const PATH_CACHE = (() => {
  const pts = []
  for (let i = 0; i <= 200; i++) pts.push(pathCurve.getPoint(i / 200))
  return pts
})()

function nearPath(x, z, margin) {
  for (const p of PATH_CACHE) {
    if (sq(x - p.x) + sq(z - p.z) < sq(margin)) return true
  }
  return false
}

function rand(min, max) { return min + Math.random() * (max - min) }

function generateTrees(count) {
  const trees = []
  for (let i = 0; i < count * 50 && trees.length < count; i++) {
    const x = rand(-FIELD, FIELD)
    const z = rand(-FIELD, FIELD * 0.7)
    if (nearPath(x, z, 4.5)) continue
    if (sq(x) + sq(z + 56) < sq(12)) continue
    let tooClose = false
    for (const t of trees) {
      if (sq(x - t.p[0]) + sq(z - t.p[2]) < sq(4)) { tooClose = true; break }
    }
    if (tooClose) continue
    trees.push({
      p: [x, 0, z],
      s: rand(0.7, 1.5),
      v: Math.floor(rand(0, TREE_MATS.length)),
    })
  }
  return trees
}

function generateBoundaryTrees() {
  const trees = []
  const bound = 69
  const spacing = 4.5
  const totalSteps = Math.floor(bound * 8 / spacing)
  for (let step = 0; step < totalSteps; step++) {
    const edge = step % Math.floor(bound * 2 / spacing)
    const side = Math.floor(step / Math.floor(bound * 2 / spacing))
    let x, z
    if (side === 0) {
      // bottom: z = -bound, x from -bound to bound
      x = -bound + edge * spacing
      z = -bound
    } else if (side === 1) {
      // right: x = bound, z from -bound to bound
      x = bound
      z = -bound + edge * spacing
    } else if (side === 2) {
      // top: z = bound, x from bound to -bound
      x = bound - edge * spacing
      z = bound
    } else {
      // left: x = -bound, z from bound to -bound
      x = -bound
      z = bound - edge * spacing
    }
    // Skip near path and fountain
    if (nearPath(x, z, 8)) continue
    if (sq(x) + sq(z + 56) < sq(8)) continue
    trees.push({
      p: [x, 0, z],
      s: rand(1.8, 2.8),
      v: Math.floor(rand(0, TREE_MATS.length)),
    })
  }
  return trees
}

function generateLamps() {
  const lamps = []
  // Path lamps — sparse, well off the path
  for (let i = 0; i < 14; i++) {
    const t = i / 14
    const p = pathCurve.getPoint(t)
    const tangent = pathCurve.getTangent(t)
    const right = new THREE.Vector3(-tangent.z, 0, tangent.x).normalize()
    const side = i % 2 === 0 ? 1 : -1
    lamps.push([p.x + right.x * 5.0 * side, 0, p.z + right.z * 5.0 * side])
  }
  // Scattered across the park
  for (let i = 0; i < 20; i++) {
    for (let j = 0; j < 30; j++) {
      const x = rand(-FIELD, FIELD)
      const z = rand(-FIELD * 0.7, FIELD * 0.7)
      if (nearPath(x, z, 5)) continue
      if (sq(x) + sq(z + 56) < sq(5)) continue
      lamps.push([x, 0, z])
      break
    }
  }
  return lamps
}

function generateBenches() {
  const benches = []
  for (let i = 0; i < 20; i++) {
    for (let j = 0; j < 30; j++) {
      const x = rand(-FIELD, FIELD)
      const z = rand(-FIELD * 0.7, FIELD * 0.7)
      if (nearPath(x, z, 5)) continue
      if (sq(x) + sq(z + 56) < sq(5)) continue
      benches.push({ p: [x, 0, z], ry: rand(0, Math.PI * 2) })
      break
    }
  }
  return benches
}

const FLOWER_COLORS = ['#ff3b6f', '#ff6e9c', '#ffda44', '#ff8844', '#ff4466', '#ff2266', '#ee3355', '#ffaa33', '#ff5555', '#ff7777', '#ff2244', '#ffbb44', '#ff6699', '#ff4488', '#ddaa44', '#ffcc66']

function SmallFountain({ position, scale = 0.35 }) {
  return <FountainModel position={position} scale={scale} />
}

const TREES   = generateTrees(60)
const BOUNDARY_TREES = generateBoundaryTrees()
const LAMPS   = generateLamps()
const BENCHES = generateBenches()
const ROCKS   = generateRocks(40)
const HEDGES  = generateHedges()
const PICNICS = generatePicnics()

// Small fountains scattered across the park — no two close together
// First 4 random, last 3 biased toward chapter 4-5 area (z: -35 to -20)
const PARK_FOUNTAINS = (() => {
  const fountains = []
  for (let i = 0; i < 7; i++) {
    for (let j = 0; j < 50; j++) {
      const x = rand(-FIELD * 0.5, FIELD * 0.5)
      const z = i < 4
        ? rand(-FIELD * 0.4, FIELD * 0.4)
        : rand(-38, -18)
      if (nearPath(x, z, 6)) continue
      if (sq(x) + sq(z + 56) < sq(6)) continue
      let tooClose = false
      for (const f of fountains) {
        if (sq(x - f.position[0]) + sq(z - f.position[2]) < sq(12)) { tooClose = true; break }
      }
      if (tooClose) continue
      fountains.push({ position: [x, 0, z], scale: rand(0.3, 0.5) })
      break
    }
  }
  return fountains
})()

// Fountain branch curves — used by GrassField to clear curved paths
export const FOUNTAIN_BRANCHES = PARK_FOUNTAINS.map((f, fi) => {
  const fp = (() => {
    let best = { idx: 0, dist: Infinity, pt: PATH_CACHE[0] }
    for (let i = 0; i < PATH_CACHE.length; i++) {
      const d = sq(f.position[0] - PATH_CACHE[i].x) + sq(f.position[2] - PATH_CACHE[i].z)
      if (d < best.dist) { best = { idx: i, dist: d, pt: PATH_CACHE[i] } }
    }
    return best.pt
  })()
  const dx = f.position[0] - fp.x
  const dz = f.position[2] - fp.z
  const dir = fi % 2 === 0 ? 1 : -1
  const midX = fp.x + dx * 0.45 + dz * 0.2 * dir
  const midZ = fp.z + dz * 0.45 - dx * 0.2 * dir
  return new THREE.CatmullRomCurve3([
    new THREE.Vector3(fp.x, 0, fp.z),
    new THREE.Vector3(midX, 0, midZ),
    new THREE.Vector3(f.position[0], 0, f.position[2]),
  ], false, 'catmullrom', 0.6)
})

// Everywhere flowers — ground patches across the whole field
const FLOWERS = (() => {
  const flowers = []
  for (let i = 0; i < 500; i++) {
    for (let j = 0; j < 10; j++) {
      const x = rand(-FIELD, FIELD)
      const z = rand(-FIELD, FIELD)
      if (nearPath(x, z, 3)) continue
      if (sq(x) + sq(z + 56) < sq(8)) continue
      flowers.push({
        p: [x, 0, z],
        color: FLOWER_COLORS[Math.floor(rand(0, FLOWER_COLORS.length))],
        scale: rand(0.5, 1.8),
      })
      break
    }
  }
  return flowers
})()

// Daisies everywhere
const TALL_FLOWERS = (() => {
  const tall = []
  for (let i = 0; i < 300; i++) {
    for (let j = 0; j < 10; j++) {
      const x = rand(-FIELD, FIELD)
      const z = rand(-FIELD, FIELD)
      if (nearPath(x, z, 3)) continue
      if (sq(x) + sq(z + 56) < sq(8)) continue
      tall.push({
        p: [x, 0, z],
        color: ['#ffffff', '#fff5e0', '#fff0f5', '#e8f0ff', '#f5f0ff'][Math.floor(rand(0, 5))],
        scale: rand(0.6, 1.7),
      })
      break
    }
  }
  return tall
})()

// Tulips everywhere
const TULIP_FLOWERS = (() => {
  const tulips = []
  for (let i = 0; i < 200; i++) {
    for (let j = 0; j < 10; j++) {
      const x = rand(-FIELD, FIELD)
      const z = rand(-FIELD, FIELD)
      if (nearPath(x, z, 3)) continue
      if (sq(x) + sq(z + 56) < sq(8)) continue
      tulips.push({
        p: [x, 0, z],
        color: ['#ff2266', '#ff6633', '#ff44aa', '#ff3366', '#ff8833', '#dd3355', '#ee4488', '#ff5544'][Math.floor(rand(0, 8))],
        scale: rand(0.6, 1.7),
      })
      break
    }
  }
  return tulips
})()

// Bushes cluster near trees
const BUSHES = (() => {
  const bushes = []
  for (let i = 0; i < 50; i++) {
    for (let j = 0; j < 20; j++) {
      const x = rand(-FIELD, FIELD)
      const z = rand(-FIELD, FIELD)
      if (nearPath(x, z, 3.5)) continue
      if (sq(x) + sq(z + 56) < sq(8)) continue
      let nearTree = false
      for (const t of TREES) {
        if (sq(x - t.p[0]) + sq(z - t.p[2]) < sq(2.5)) { nearTree = true; break }
      }
      if (!nearTree && Math.random() > 0.2) continue
      bushes.push({ p: [x, 0, z], s: rand(0.3, 0.65) })
      break
    }
  }
  return bushes
})()

// ─── Fountain flower circle — vibrant ring around the main fountain ──────────
function FountainFlowerCircle() {
  const patches = useMemo(() => {
    const count = 16
    const radius = 3.5
    const result = []
    const colors = ['#ff3b6f', '#ffda44', '#ff8844', '#ff4466', '#ee3355', '#ff6699', '#ffaa33', '#ff2266', '#ff5555', '#ffbb44', '#ff4488', '#ff3377', '#ddaa44', '#ffcc66', '#ff6655', '#ff8844']
    for (let i = 0; i < count; i++) {
      const angle = (i / count) * Math.PI * 2
      const x = Math.cos(angle) * radius
      const z = -56 + Math.sin(angle) * radius
      result.push({
        p: [x, 0, z],
        color: colors[i],
        type: i % 4,
        scale: 0.85 + (i % 3) * 0.18,
      })
    }
    return result
  }, [])

  return (
    <group>
      {patches.map((patch, i) =>
        patch.type === 0 ? <FlowerPatch key={i} p={patch.p} color={patch.color} count={6} scale={patch.scale} /> :
        patch.type === 1 ? <DaisyPatch key={i} p={patch.p} color={patch.color} count={4} scale={patch.scale} /> :
        patch.type === 2 ? <TulipPatch key={i} p={patch.p} color={patch.color} count={3} scale={patch.scale} /> :
        <FlowerPatch key={i} p={patch.p} color={patch.color} count={5} scale={patch.scale} />
      )}
    </group>
  )
}

export function ParkEnvironment() {
  const concTex  = useMemo(() => makeConcreteTex(), [])
  const pathGeo  = useMemo(() => buildPathGeometry(pathCurve, 3.6, 200), [])
  // Compute ring positions directly from the curve so coin always sits inside the ring
  const stopPositions = useMemo(() =>
    FEATURE_STOPS.map(s => pathCurve.getPointAt(s.t)),
    []
  )
  // Side walking paths branching off the main path toward the corners
  const sidePaths = useMemo(() => {
    const leftCurve = new THREE.CatmullRomCurve3([
      new THREE.Vector3(-3, 0.06, -13),
      new THREE.Vector3(-10, 0.06, -10),
      new THREE.Vector3(-20, 0.06, -15),
      new THREE.Vector3(-32, 0.06, -22),
      new THREE.Vector3(-38, 0.06, -30),
    ], false, 'catmullrom', 0.5)
    const rightCurve = new THREE.CatmullRomCurve3([
      new THREE.Vector3(1, 0.06, -16),
      new THREE.Vector3(10, 0.06, -12),
      new THREE.Vector3(20, 0.06, -16),
      new THREE.Vector3(32, 0.06, -24),
      new THREE.Vector3(38, 0.06, -32),
    ], false, 'catmullrom', 0.5)
    return {
      left: buildPathGeometry(leftCurve, 2.2, 60),
      right: buildPathGeometry(rightCurve, 2.2, 60),
    }
  }, [])

  // Refs for tree sway — single useFrame instead of per-tree hooks
  const treeRefs = useRef([])

  useFrame(({ clock }) => {
    const t = clock.elapsedTime * 0.45
    treeRefs.current.forEach((ref, i) => {
      if (!ref) return
      const ph = i * 0.74  // unique phase per tree
      // Gentle sway: very subtle so it reads as wind, not wobble
      ref.rotation.z = Math.sin(t * 0.7  + ph) * 0.016
      ref.rotation.x = Math.cos(t * 0.52 + ph + 0.9) * 0.010
    })
  })

  return (
    <group>
      {/* Ground plane — dark soil, grass blades are the only green */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} receiveShadow material={SOIL_MAT}>
        <planeGeometry args={[140, 140, 1, 1]} />
      </mesh>

      {/* Concrete main path */}
      <mesh geometry={pathGeo} receiveShadow>
        <meshStandardMaterial map={concTex} color="#cfc0a0" roughness={0.82} />
      </mesh>

      {/* Side walking paths snaking toward corners */}
      <mesh geometry={sidePaths.left} receiveShadow>
        <meshStandardMaterial map={concTex} color="#cfc0a0" roughness={0.85} />
      </mesh>
      <mesh geometry={sidePaths.right} receiveShadow>
        <meshStandardMaterial map={concTex} color="#cfc0a0" roughness={0.85} />
      </mesh>

      {/* Animated grass blades — excludes fountain branch paths */}
      <GrassField branchCurves={FOUNTAIN_BRANCHES} exclusions={[{ x: 0, z: -56, radius: 10 }]} />

      {/* Trees — refs collected for sway animation */}
      {TREES.map((t, i) => (
        <NaturalTree
          key={i}
          treeRef={el => treeRefs.current[i] = el}
          position={t.p}
          s={t.s}
          v={t.v}
        />
      ))}
      {/* Boundary trees — autumn colors, around the edge */}
      {BOUNDARY_TREES.map((t, i) => (
        <NaturalTree
          key={`b${i}`}
          treeRef={el => treeRefs.current[TREES.length + i] = el}
          position={t.p}
          s={t.s}
          v={t.v}
        />
      ))}

      {/* Bushes */}
      {BUSHES.map((b, i) => <Bush key={i} p={b.p} s={b.s} />)}

      {/* Flowers — ground patches across the park */}
      {FLOWERS.map((f, i) => <FlowerPatch key={i} p={f.p} color={f.color} count={7} scale={f.scale} />)}

      {/* Daisies everywhere */}
      {TALL_FLOWERS.map((f, i) => <DaisyPatch key={i} p={f.p} color={f.color} count={5} scale={f.scale} />)}

      {/* Tulips everywhere */}
      {TULIP_FLOWERS.map((f, i) => <TulipPatch key={i} p={f.p} color={f.color} count={4} scale={f.scale} />)}

      {/* Benches */}
      {BENCHES.map((b, i) => <Bench key={i} p={b.p} ry={b.ry} />)}

      {/* Lamp posts */}
      {LAMPS.map((l, i) => <LampPost key={i} p={l} />)}

      {/* Feature stop rings — positions computed from curve so coin lands centered */}
      {stopPositions.map((pt, i) => <StopRing key={i} position={[pt.x, 0, pt.z]} />)}

      {/* Gazebo in the far background — moved away from the path */}
      <Gazebo position={[-36, 0, -68]} ry={-0.3} />

      {/* Topiary hedges along the path */}
      {HEDGES.map((h, i) => <TopiaryHedge key={i} p={h.p} ry={h.ry} length={h.length} />)}

      {/* Rocks scattered around */}
      {ROCKS.map((r, i) => <Rock key={i} p={r.p} s={r.s} v={r.v} />)}

      {/* Picnic blankets near benches */}
      {PICNICS.map((pk, i) => <PicnicSet key={i} p={pk.p} ry={pk.ry} />)}

      {/* Fireflies — glowing particles */}
      <FireflySystem />

      {/* Main fountain — behind the path end, coin arcs into it */}
      <FountainModel position={[0, 0, -56]} scale={4.5} />

      {/* Flower circle surrounding the fountain base */}
      <FountainFlowerCircle />

      {/* Park fountains scattered around */}
      {PARK_FOUNTAINS.map((f, i) => <SmallFountain key={i} position={f.position} scale={f.scale} />)}
    </group>
  )
}

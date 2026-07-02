import { useRef, useMemo, useEffect } from 'react'
import { useFrame } from '@react-three/fiber'
import * as THREE from 'three'
import { pathCurve } from './PathSystem'

const BLADE_W     = 0.09
const BLADE_H     = 0.72
const GRASS_COUNT = 240000
const FIELD_SIZE  = 135
const PATH_MARGIN = 2.2
const BRANCH_MARGIN = 1.0

const PATH_SAMPLES = 150
let pathSamples = null
const CELL = 6
let pathGrid = null

function buildPathGrid() {
  if (pathGrid) return
  pathGrid = new Set()
  pathSamples = []
  const half = FIELD_SIZE / 2
  for (let i = 0; i <= PATH_SAMPLES; i++) {
    const pt = pathCurve.getPoint(i / PATH_SAMPLES)
    pathSamples.push({ x: pt.x, z: pt.z })
    const cx = Math.floor((pt.x + half) / CELL)
    const cz = Math.floor((pt.z + half) / CELL)
    for (let dx = -1; dx <= 1; dx++)
      for (let dz = -1; dz <= 1; dz++)
        pathGrid.add(`${cx + dx},${cz + dz}`)
  }
}

function nearPath(x, z, branchCurves, exclusions) {
  buildPathGrid()
  const half = FIELD_SIZE / 2
  const cx = Math.floor((x + half) / CELL)
  const cz = Math.floor((z + half) / CELL)
  if (pathGrid.has(`${cx},${cz}`)) {
    for (let i = 0; i < pathSamples.length; i++) {
      const dx = x - pathSamples[i].x
      const dz = z - pathSamples[i].z
      if (dx * dx + dz * dz < PATH_MARGIN * PATH_MARGIN) return true
    }
  }
  // Check fountain branch curves
  if (branchCurves) {
    for (const curve of branchCurves) {
      for (let i = 0; i <= 30; i++) {
        const pt = curve.getPoint(i / 30)
        const dx = x - pt.x
        const dz = z - pt.z
        if (dx * dx + dz * dz < BRANCH_MARGIN * BRANCH_MARGIN) return true
      }
    }
  }
  // Additional exclusion circles (for large objects like the main fountain)
  if (exclusions) {
    for (const ex of exclusions) {
      const dx = x - ex.x
      const dz = z - ex.z
      if (dx * dx + dz * dz < ex.radius * ex.radius) return true
    }
  }
  return false
}

// Bruno Simon technique: per-blade hash from world pos → colour variation
// Figure-8 wind pattern + secondary micro-flutter = Genshin-quality motion
const VERT = /* glsl */`
uniform float uTime;
varying vec2  vUv;
varying float vSeed;
varying float vAO;

void main() {
  vUv  = uv;
  vec3 iPos = vec3(instanceMatrix[3]);
  vSeed = fract(sin(dot(iPos.xz, vec2(127.1, 311.7))) * 43758.5453);
  vAO   = uv.y;

  vec3  pos       = position;
  float windPhase = uTime * 1.35 + iPos.x * 0.36 + iPos.z * 0.25;
  float flex      = uv.y * uv.y;

  float wx = sin(windPhase)              * 0.30
           + sin(windPhase * 0.46 + 1.1) * 0.11;
  float wz = cos(windPhase * 0.78 + 0.4) * 0.17
           + sin(windPhase * 1.25 + 0.7) * 0.05;
  float flutter = sin(uTime * 4.8 + iPos.x * 0.8 + iPos.z * 0.6 + vSeed * 6.28) * 0.035;

  pos.x += (wx + flutter) * flex;
  pos.z +=  wz             * flex;

  gl_Position = projectionMatrix * modelViewMatrix * instanceMatrix * vec4(pos, 1.0);
}
`

// 3 colour palettes selected by hash — warm tip highlight + AO at root
const FRAG = /* glsl */`
varying vec2  vUv;
varying float vSeed;
varying float vAO;

void main() {
  // Palette A — forest green
  vec3 baseA = vec3(0.08, 0.19, 0.04);
  vec3 midA  = vec3(0.22, 0.52, 0.11);
  vec3 tipA  = vec3(0.44, 0.80, 0.20);
  // Palette B — vivid lime
  vec3 baseB = vec3(0.10, 0.22, 0.05);
  vec3 midB  = vec3(0.30, 0.62, 0.14);
  vec3 tipB  = vec3(0.54, 0.88, 0.24);
  // Palette C — warm olive / yellow-green (sun-bleached)
  vec3 baseC = vec3(0.12, 0.21, 0.03);
  vec3 midC  = vec3(0.36, 0.64, 0.10);
  vec3 tipC  = vec3(0.62, 0.88, 0.18);

  vec3 base, mid, tip;
  if      (vSeed < 0.33) { base = baseA; mid = midA; tip = tipA; }
  else if (vSeed < 0.66) { base = baseB; mid = midB; tip = tipB; }
  else                   { base = baseC; mid = midC; tip = tipC; }

  float t = vUv.y;
  vec3 color = t < 0.5
    ? mix(base, mid, t * 2.0)
    : mix(mid,  tip, (t - 0.5) * 2.0);

  // Warm sunlight catch at very tips
  color += vec3(0.10, 0.08, 0.01) * pow(t, 5.0);

  // Fake floor bounce at base (Bruno Simon indirect light technique)
  color = mix(color * vec3(1.0, 0.92, 0.78), color, smoothstep(0.0, 0.25, t));

  // AO darkening at root
  color *= mix(0.60, 1.0, vAO);

  gl_FragColor = vec4(color, 1.0);
}
`

export function GrassField({ branchCurves, exclusions }) {
  const meshRef = useRef()

  const { geo, mat } = useMemo(() => {
    const g = new THREE.PlaneGeometry(BLADE_W, BLADE_H, 1, 5)
    g.translate(0, BLADE_H / 2, 0)
    const m = new THREE.ShaderMaterial({
      vertexShader:   VERT,
      fragmentShader: FRAG,
      uniforms: { uTime: { value: 0 } },
      side: THREE.DoubleSide,
    })
    return { geo: g, mat: m }
  }, [])

  useEffect(() => {
    if (!meshRef.current) return
    const dummy = new THREE.Object3D()
    let idx = 0
    for (let tries = 0; tries < GRASS_COUNT * 8 && idx < GRASS_COUNT; tries++) {
      const x = (Math.random() - 0.5) * FIELD_SIZE
      const z = (Math.random() - 0.5) * FIELD_SIZE
      if (nearPath(x, z, branchCurves, exclusions)) continue
      dummy.position.set(x, 0, z)
      dummy.rotation.y = Math.random() * Math.PI * 2
      dummy.scale.set(1, 0.70 + Math.random() * 0.85, 1)
      dummy.updateMatrix()
      meshRef.current.setMatrixAt(idx++, dummy.matrix)
    }
    meshRef.current.instanceMatrix.needsUpdate = true
  }, [branchCurves])

  useFrame(({ clock }) => {
    mat.uniforms.uTime.value = clock.elapsedTime
  })

  return (
    <instancedMesh
      ref={meshRef}
      args={[geo, mat, GRASS_COUNT]}
      frustumCulled={false}
    />
  )
}

import * as THREE from 'three'

export const COIN_RADIUS = 0.65   // visual radius = geometry scale

// Winding path through the park, ending past the fountain
export const PATH_WAYPOINTS = [
  new THREE.Vector3(0, 0, 10),      // Start (where coin lands from sky)
  new THREE.Vector3(0, 0, 6),
  new THREE.Vector3(-2, 0, 2),
  new THREE.Vector3(-5, 0, -1),     // Feature 1 zone
  new THREE.Vector3(-7, 0, -5),
  new THREE.Vector3(-6, 0, -9),     // Feature 2 zone
  new THREE.Vector3(-3, 0, -13),
  new THREE.Vector3(1, 0, -16),     // Feature 3 zone
  new THREE.Vector3(4, 0, -20),
  new THREE.Vector3(4, 0, -24),     // Feature 4 zone
  new THREE.Vector3(1, 0, -27),
  new THREE.Vector3(0, 0, -30),
  new THREE.Vector3(0, 0, -36),
  new THREE.Vector3(0, 0, -42),     // Ends before fountain — coin arcs up from here
]

export const pathCurve = new THREE.CatmullRomCurve3(PATH_WAYPOINTS, false, 'catmullrom', 0.5)

export const FEATURE_STOPS = [
  { t: 0.22, chapter: 1 },
  { t: 0.36, chapter: 2 },
  { t: 0.50, chapter: 3 },
  { t: 0.64, chapter: 4 },
  { t: 0.88, chapter: 5 },
]

export function getScrollState(p) {
  // 0.00–0.08 : opening
  // 0.08–0.25 : drop
  // 0.25–0.34 : rolling → Feature 1
  // 0.34–0.42 : stop ch1
  // 0.42–0.50 : rolling → Feature 2
  // 0.50–0.58 : stop ch2
  // 0.58–0.64 : rolling → Feature 3
  // 0.64–0.71 : stop ch3
  // 0.71–0.77 : rolling → Feature 4
  // 0.77–0.84 : stop ch4
  // 0.84–0.90 : rolling → Feature 5 (past fountain)
  // 0.90–0.95 : stop ch5
  // 0.95–0.97 : rolling → fountain
  // 0.97–1.00 : fountain

  if (p < 0.08) return { phase: 'opening', pathT: 0, dropT: 0, fountainT: 0 }
  if (p < 0.25) return { phase: 'drop', pathT: 0, dropT: lerp01((p - 0.08) / 0.17), fountainT: 0 }
  if (p < 0.34) return { phase: 'rolling', pathT: lerp(0, 0.22, (p - 0.25) / 0.09), dropT: 0, fountainT: 0 }
  if (p < 0.42) return { phase: 'stop', pathT: 0.22, chapter: 1, dropT: 0, fountainT: 0 }
  if (p < 0.50) return { phase: 'rolling', pathT: lerp(0.22, 0.36, (p - 0.42) / 0.08), dropT: 0, fountainT: 0 }
  if (p < 0.58) return { phase: 'stop', pathT: 0.36, chapter: 2, dropT: 0, fountainT: 0 }
  if (p < 0.64) return { phase: 'rolling', pathT: lerp(0.36, 0.50, (p - 0.58) / 0.06), dropT: 0, fountainT: 0 }
  if (p < 0.71) return { phase: 'stop', pathT: 0.50, chapter: 3, dropT: 0, fountainT: 0 }
  if (p < 0.77) return { phase: 'rolling', pathT: lerp(0.50, 0.64, (p - 0.71) / 0.06), dropT: 0, fountainT: 0 }
  if (p < 0.84) return { phase: 'stop', pathT: 0.64, chapter: 4, dropT: 0, fountainT: 0 }
  if (p < 0.90) return { phase: 'rolling', pathT: lerp(0.64, 0.88, (p - 0.84) / 0.06), dropT: 0, fountainT: 0 }
  if (p < 0.95) return { phase: 'stop', pathT: 0.88, chapter: 5, dropT: 0, fountainT: 0 }
  if (p < 0.97) return { phase: 'rolling', pathT: lerp(0.88, 1.0, (p - 0.95) / 0.02), dropT: 0, fountainT: 0 }
  return { phase: 'fountain', pathT: 1.0, dropT: 0, fountainT: lerp01((p - 0.97) / 0.03) }
}

function lerp(a, b, t) { return a + (b - a) * lerp01(t) }
function lerp01(t) { return Math.max(0, Math.min(1, t)) }

export function buildPathGeometry(curve, width = 3.5, steps = 180) {
  const positions = []
  const uvs = []
  const indices = []
  const up = new THREE.Vector3(0, 1, 0)
  const H = 0.06

  for (let i = 0; i <= steps; i++) {
    const t = i / steps
    const pt = curve.getPoint(t)
    const tangent = curve.getTangent(t)
    const right = new THREE.Vector3().crossVectors(tangent, up).normalize()
    const u = t * 14

    positions.push(
      pt.x - right.x * width / 2, H, pt.z - right.z * width / 2,
      pt.x + right.x * width / 2, H, pt.z + right.z * width / 2,
    )
    uvs.push(0, u, 1, u)
  }

  for (let i = 0; i < steps; i++) {
    const b = i * 2
    indices.push(b, b + 2, b + 1)
    indices.push(b + 1, b + 2, b + 3)
  }

  const geo = new THREE.BufferGeometry()
  geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3))
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2))
  geo.setIndex(indices)
  geo.computeVertexNormals()
  return geo
}

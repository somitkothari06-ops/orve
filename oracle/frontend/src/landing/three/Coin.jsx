import { useMemo } from 'react'
import * as THREE from 'three'

// ─── Real Indian 10 Rupee Coin — bimetallic, bright ──────────────────────────
// Outer ring: Ferro-nickel (silvery-white)
// Inner disc: Aluminium bronze (warm gold)

function drawHeads(size) {
  const c = document.createElement('canvas')
  c.width = c.height = size
  const ctx = c.getContext('2d')
  const cx = size / 2, cy = size / 2, R = size / 2 - 2

  // ── Outer silver ring ────────────────────────────────────────────────────
  ctx.fillStyle = '#d2d6e0'
  ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2); ctx.fill()

  // Fine radial line texture on silver ring
  ctx.save()
  ctx.globalAlpha = 0.18
  ctx.strokeStyle = '#fff'
  ctx.lineWidth = 0.5
  for (let a = 0; a < Math.PI * 2; a += 0.018) {
    const inner = R * 0.64, outer = R * 0.97
    ctx.beginPath()
    ctx.moveTo(cx + Math.cos(a) * inner, cy + Math.sin(a) * inner)
    ctx.lineTo(cx + Math.cos(a) * outer, cy + Math.sin(a) * outer)
    ctx.stroke()
  }
  ctx.restore()

  // ── Inner gold disc ──────────────────────────────────────────────────────
  const goldR = R * 0.62
  const goldGrad = ctx.createRadialGradient(cx - goldR*0.2, cy - goldR*0.2, 0, cx, cy, goldR)
  goldGrad.addColorStop(0, '#f0c840')
  goldGrad.addColorStop(0.4, '#d4a020')
  goldGrad.addColorStop(1, '#b88010')
  ctx.fillStyle = goldGrad
  ctx.beginPath(); ctx.arc(cx, cy, goldR, 0, Math.PI * 2); ctx.fill()

  // Gold disc inner highlight ring
  ctx.strokeStyle = 'rgba(255,220,100,0.6)'
  ctx.lineWidth = 1.5
  ctx.beginPath(); ctx.arc(cx, cy, goldR - 4, 0, Math.PI * 2); ctx.stroke()

  // ── Dividing rim between silver and gold ────────────────────────────────
  ctx.strokeStyle = '#8a7030'
  ctx.lineWidth = 2.5
  ctx.beginPath(); ctx.arc(cx, cy, goldR + 1, 0, Math.PI * 2); ctx.stroke()
  ctx.strokeStyle = '#e8e0d0'
  ctx.lineWidth = 1
  ctx.beginPath(); ctx.arc(cx, cy, goldR + 3, 0, Math.PI * 2); ctx.stroke()

  // ── Outer ring text: "भारत" (top arc) ───────────────────────────────────
  ctx.save(); ctx.translate(cx, cy)
  const bharat = 'भारत'
  const tR = R * 0.82
  const span = Math.PI * 0.52, start = -Math.PI / 2 - span / 2
  ctx.font = `bold ${Math.round(size * 0.062)}px serif`
  ctx.fillStyle = '#1a1208'
  ctx.textAlign = 'center'; ctx.textBaseline = 'middle'
  bharat.split('').forEach((ch, i) => {
    const a = start + (i / (bharat.length - 1)) * span
    ctx.save()
    ctx.rotate(a); ctx.translate(0, -tR); ctx.rotate(Math.PI / 2)
    ctx.fillText(ch, 0, 0); ctx.restore()
  })

  // "INDIA" (bottom arc)
  const india = 'INDIA'
  const iStart = Math.PI / 2 - (Math.PI * 0.42) / 2
  ctx.font = `bold ${Math.round(size * 0.052)}px sans-serif`
  ctx.fillStyle = '#1a1208'
  india.split('').forEach((ch, i) => {
    const a = iStart + (i / (india.length - 1)) * (Math.PI * 0.42)
    ctx.save()
    ctx.rotate(a); ctx.translate(0, -tR); ctx.rotate(Math.PI / 2)
    ctx.fillText(ch, 0, 0); ctx.restore()
  })
  ctx.restore()

  // ── Ashoka Lion Capital (inner disc) ─────────────────────────────────────
  ctx.save(); ctx.translate(cx, cy - size * 0.01)
  const g = '#5a3800', gb = '#c89030', gg = '#e0b040'

  // Base / abacus
  ctx.fillStyle = gb
  ctx.fillRect(-size*0.22, size*0.14, size*0.44, size*0.04)
  ctx.fillRect(-size*0.16, size*0.18, size*0.32, size*0.025)

  // Bell / pillar capital
  ctx.fillStyle = gb
  ctx.beginPath()
  ctx.ellipse(0, size*0.09, size*0.14, size*0.055, 0, 0, Math.PI*2)
  ctx.fill()
  ctx.fillStyle = gg
  ctx.beginPath()
  ctx.ellipse(0, size*0.07, size*0.10, size*0.04, 0, 0, Math.PI*2)
  ctx.fill()

  // Four lions — top platform (stylised)
  const drawLion = (x, y, flip) => {
    ctx.save(); ctx.translate(x, y); if (flip) ctx.scale(-1, 1)
    // Body
    ctx.fillStyle = gb
    ctx.beginPath(); ctx.ellipse(0, 0, size*0.058, size*0.034, 0, 0, Math.PI*2); ctx.fill()
    // Head
    ctx.beginPath(); ctx.arc(-size*0.048, -size*0.028, size*0.028, 0, Math.PI*2); ctx.fill()
    // Mane ring
    ctx.strokeStyle = g; ctx.lineWidth = 1.5
    ctx.beginPath(); ctx.arc(-size*0.048, -size*0.028, size*0.034, 0, Math.PI*2); ctx.stroke()
    // Ears
    ctx.fillStyle = gg
    ctx.beginPath(); ctx.arc(-size*0.072, -size*0.050, size*0.010, 0, Math.PI*2); ctx.fill()
    // Tail curl
    ctx.strokeStyle = gb; ctx.lineWidth = 2
    ctx.beginPath()
    ctx.moveTo(size*0.052, -size*0.015)
    ctx.quadraticCurveTo(size*0.075, -size*0.055, size*0.052, -size*0.070)
    ctx.stroke()
    ctx.restore()
  }
  drawLion(-size*0.11, size*0.01, false)
  drawLion( size*0.11, size*0.01, true)

  // Dharma Chakra wheel (centered)
  const wR = size * 0.055, wY = -size * 0.075
  ctx.strokeStyle = g; ctx.lineWidth = 2
  ctx.beginPath(); ctx.arc(0, wY, wR, 0, Math.PI*2); ctx.stroke()
  ctx.lineWidth = 1
  ctx.beginPath(); ctx.arc(0, wY, wR * 0.75, 0, Math.PI*2); ctx.stroke()
  ctx.fillStyle = gb
  ctx.beginPath(); ctx.arc(0, wY, wR * 0.15, 0, Math.PI*2); ctx.fill()
  ctx.strokeStyle = gb; ctx.lineWidth = 1.2
  for (let i = 0; i < 24; i++) {
    const a = (i / 24) * Math.PI * 2
    ctx.beginPath()
    ctx.moveTo(Math.cos(a) * wR * 0.15, wY + Math.sin(a) * wR * 0.15)
    ctx.lineTo(Math.cos(a) * wR * 0.75, wY + Math.sin(a) * wR * 0.75)
    ctx.stroke()
  }

  // "सत्यमेव जयते" inscription
  ctx.font = `${Math.round(size * 0.042)}px serif`
  ctx.fillStyle = '#3a2200'
  ctx.textAlign = 'center'; ctx.textBaseline = 'middle'
  ctx.fillText('सत्यमेव जयते', 0, size * 0.215)
  ctx.restore()

  return new THREE.CanvasTexture(c)
}

function drawTails(size) {
  const c = document.createElement('canvas')
  c.width = c.height = size
  const ctx = c.getContext('2d')
  const cx = size / 2, cy = size / 2, R = size / 2 - 2

  // ── Outer silver ring ────────────────────────────────────────────────────
  ctx.fillStyle = '#d2d6e0'
  ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2); ctx.fill()

  // Radial lines on silver
  ctx.save(); ctx.globalAlpha = 0.15; ctx.strokeStyle = '#fff'; ctx.lineWidth = 0.5
  for (let a = 0; a < Math.PI * 2; a += 0.018) {
    const inner = R * 0.64, outer = R * 0.97
    ctx.beginPath()
    ctx.moveTo(cx + Math.cos(a) * inner, cy + Math.sin(a) * inner)
    ctx.lineTo(cx + Math.cos(a) * outer, cy + Math.sin(a) * outer)
    ctx.stroke()
  }
  ctx.restore()

  // ── Inner gold disc ──────────────────────────────────────────────────────
  const goldR = R * 0.62
  const goldGrad = ctx.createRadialGradient(cx - goldR*0.25, cy - goldR*0.25, 0, cx, cy, goldR)
  goldGrad.addColorStop(0, '#f8d050')
  goldGrad.addColorStop(0.5, '#d8a820')
  goldGrad.addColorStop(1, '#b07810')
  ctx.fillStyle = goldGrad
  ctx.beginPath(); ctx.arc(cx, cy, goldR, 0, Math.PI * 2); ctx.fill()

  // Dividing rim
  ctx.strokeStyle = '#8a7030'; ctx.lineWidth = 2.5
  ctx.beginPath(); ctx.arc(cx, cy, goldR + 1, 0, Math.PI * 2); ctx.stroke()
  ctx.strokeStyle = '#e8e0d0'; ctx.lineWidth = 1
  ctx.beginPath(); ctx.arc(cx, cy, goldR + 3, 0, Math.PI * 2); ctx.stroke()

  // ── Outer ring: "दस रुपये" (top), "TEN RUPEES" (bottom) ─────────────────
  ctx.save(); ctx.translate(cx, cy)
  const tR = R * 0.82
  const hi = 'दस रुपये'
  ctx.font = `bold ${Math.round(size * 0.054)}px serif`
  ctx.fillStyle = '#1a1208'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'
  const hiSpan = Math.PI * 0.48, hiStart = -Math.PI / 2 - hiSpan / 2
  hi.split('').forEach((ch, i) => {
    const a = hiStart + (i / (hi.length - 1)) * hiSpan
    ctx.save(); ctx.rotate(a); ctx.translate(0, -tR); ctx.rotate(Math.PI / 2)
    ctx.fillText(ch, 0, 0); ctx.restore()
  })
  const en = 'TEN RUPEES'
  ctx.font = `bold ${Math.round(size * 0.042)}px sans-serif`
  const enSpan = Math.PI * 0.52, enStart = Math.PI / 2 - enSpan / 2
  en.split('').forEach((ch, i) => {
    const a = enStart + (i / (en.length - 1)) * enSpan
    ctx.save(); ctx.rotate(a); ctx.translate(0, -tR); ctx.rotate(Math.PI / 2)
    ctx.fillText(ch, 0, 0); ctx.restore()
  })
  ctx.restore()

  // ── Inner disc: large ₹ and 10 ──────────────────────────────────────────
  ctx.save(); ctx.translate(cx, cy)

  // Decorative grain stalks flanking
  ctx.strokeStyle = '#7a5010'; ctx.lineWidth = 1.5
  for (let side = -1; side <= 1; side += 2) {
    for (let i = 0; i < 5; i++) {
      const yOff = -size * 0.05 + i * size * 0.06
      const xBase = side * size * 0.18
      ctx.beginPath()
      ctx.moveTo(xBase, size * 0.08 + yOff - size * 0.12)
      ctx.lineTo(xBase, size * 0.08 + yOff)
      ctx.stroke()
      // Grain head
      ctx.fillStyle = '#a07828'
      ctx.beginPath()
      ctx.ellipse(xBase + side * size * 0.012, size * 0.08 + yOff - size * 0.14, size * 0.014, size * 0.024, side * 0.3, 0, Math.PI*2)
      ctx.fill()
    }
  }

  // Large "₹" with "10" denomination
  ctx.font = `900 ${Math.round(size * 0.20)}px sans-serif`
  ctx.fillStyle = '#5a3800'
  ctx.textAlign = 'center'; ctx.textBaseline = 'middle'
  ctx.fillText('₹', -size * 0.04, -size * 0.04)

  ctx.font = `900 ${Math.round(size * 0.22)}px sans-serif`
  ctx.fillStyle = '#3a2400'
  ctx.fillText('10', size * 0.04, size * 0.07)

  // Year
  ctx.font = `300 ${Math.round(size * 0.040)}px sans-serif`
  ctx.fillStyle = '#7a5010'
  ctx.fillText('2019', 0, size * 0.225)

  ctx.restore()
  return new THREE.CanvasTexture(c)
}

// ─── Edge geometry with security ridges ───────────────────────────────────────
function buildEdgeGeom() {
  const g = new THREE.CylinderGeometry(1, 1, 0.13, 160, 1, true)
  const pos = g.attributes.position
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i), z = pos.getZ(i)
    const angle = Math.atan2(z, x)
    // Interrupted security pattern — groups of 8 ridges separated by plain bands
    const sectionAngle = (angle + Math.PI) / (Math.PI * 2)
    const sectionIdx = Math.floor(sectionAngle * 20)
    const amp = sectionIdx % 2 === 0 ? 0.024 : 0.006
    const bump = 1 + Math.cos(angle * 160) * amp
    pos.setX(i, x * bump); pos.setZ(i, z * bump)
  }
  pos.needsUpdate = true; g.computeVertexNormals()
  return g
}

export function Coin() {
  const { edgeGeom, edgeMat, outerRingMat, innerDiscMat, headsFaceMat, tailsFaceMat } = useMemo(() => {
    const headsMap = drawHeads(1024)
    const tailsMap = drawTails(1024)

    return {
      edgeGeom: buildEdgeGeom(),

      // Edge — warm gold, moderate metalness so diffuse color shows through
      edgeMat: new THREE.MeshStandardMaterial({
        color: '#c8a830',
        metalness: 0.75,
        roughness: 0.18,
        emissive: new THREE.Color('#6a4a00'),
        emissiveIntensity: 0.28,
      }),

      // Outer ring on face (silver) — not used separately, kept for potential use
      outerRingMat: new THREE.MeshStandardMaterial({
        color: '#c8ccd4',
        metalness: 0.65,
        roughness: 0.20,
        emissive: new THREE.Color('#202830'),
        emissiveIntensity: 0.06,
      }),

      // Inner disc (gold) — not used separately, kept for potential use
      innerDiscMat: new THREE.MeshStandardMaterial({
        color: '#d4a428',
        metalness: 0.70,
        roughness: 0.15,
        emissive: new THREE.Color('#c87820'),
        emissiveIntensity: 0.20,
      }),

      // Heads face — texture drives the color; moderate metalness so texture stays visible
      headsFaceMat: new THREE.MeshStandardMaterial({
        color: '#ffffff',
        map: headsMap,
        metalness: 0.55,
        roughness: 0.18,
        emissive: new THREE.Color('#a06000'),
        emissiveMap: headsMap,
        emissiveIntensity: 0.45,
      }),

      // Tails face
      tailsFaceMat: new THREE.MeshStandardMaterial({
        color: '#ffffff',
        map: tailsMap,
        metalness: 0.55,
        roughness: 0.18,
        emissive: new THREE.Color('#a06000'),
        emissiveMap: tailsMap,
        emissiveIntensity: 0.45,
      }),
    }
  }, [])

  return (
    <group>
      {/* Ridged outer edge */}
      <mesh geometry={edgeGeom} material={edgeMat} castShadow />

      {/* ── Heads face (top, +Y) ──────────────────────────────────────── */}
      {/* Full face with texture (bimetallic drawn in canvas) */}
      <mesh position={[0, 0.066, 0]} rotation={[-Math.PI / 2, 0, 0]} castShadow>
        <circleGeometry args={[0.985, 128]} />
        <primitive object={headsFaceMat} attach="material" />
      </mesh>

      {/* ── Tails face (bottom, -Y) ───────────────────────────────────── */}
      <mesh position={[0, -0.066, 0]} rotation={[Math.PI / 2, 0, 0]} castShadow>
        <circleGeometry args={[0.985, 128]} />
        <primitive object={tailsFaceMat} attach="material" />
      </mesh>
    </group>
  )
}

import { useRef, useMemo, useState } from 'react'
import { useFrame, useThree } from '@react-three/fiber'
import * as THREE from 'three'
import { Html } from '@react-three/drei'
import { useNavigate } from 'react-router-dom'
import { NewCoin } from './NewCoin'
import { ParkEnvironment } from './ParkEnvironment'
import { CloudSystem } from './CloudSystem'
import { BirdSystem } from './BirdSystem'
import { pathCurve, getScrollState, COIN_RADIUS } from './PathSystem'
import { SplashSystem } from './SplashSystem'

const _up     = new THREE.Vector3(0, 1, 0)
const _q1     = new THREE.Quaternion()
const _q2     = new THREE.Quaternion()
const _qTmp   = new THREE.Quaternion()
const _tangent2 = new THREE.Vector3()
const _tangent1 = new THREE.Vector3()
const _normal   = new THREE.Vector3()
const _camPos = new THREE.Vector3()
const _camTgt = new THREE.Vector3()
const _noon   = new THREE.Color('#6ec6f0')
const _sky    = new THREE.Color('#87ceeb')
const _flash  = new THREE.Color('#b8e8ff')
const _bgCur  = new THREE.Color()

const GROUND_Y       = 0.06   // path surface height
const OPEN_HEIGHT    = 22
const OPEN_Z         = 10
const OPEN_CAM_DIST  = 2.8
const FOUNTAIN_POS   = new THREE.Vector3(0, 0, -56)
const PATH_END_Z     = -42
const APEX_HEIGHT    = 14
const APEX_Z         = -49
const ENTRY_HEIGHT   = 10.5

function easeInCubic(t) { return t * t * t }
function easeInOut(t)   { return t < 0.5 ? 2*t*t : -1+(4-2*t)*t }

function springX(x, v, target, stiff, damp, dt) {
  const f = (target - x) * stiff
  const d = v * damp
  v += (f - d) * dt
  x += v * dt
  return { x, v }
}

function vecSpring(pos, vel, target, stiff, damp, dt) {
  const sx = springX(pos.x, vel.x, target.x, stiff, damp, dt)
  const sy = springX(pos.y, vel.y, target.y, stiff, damp, dt)
  const sz = springX(pos.z, vel.z, target.z, stiff, damp, dt)
  pos.set(sx.x, sy.x, sz.x)
  vel.set(sx.v, sy.v, sz.v)
}

// Timeline constants (seconds from fountain start)
const T_ASCEND    = 2.0    // coin arcs from path end up to apex above fountain
const T_SOAR      = 3.5    // hover at apex
const T_DIVE      = 4.5    // wind-up shake begins
const T_ENTRY     = 6.0    // coin hits water
const T_SPLASH_END = 7.5   // splash settles
const T_REVEAL    = 9.5    // sign-in buttons appear
const T_FINALE    = 12.0

export function LiveScene({ scrollProgress, lastUserScroll, autoActive, onReveal }) {
  const coinGroupRef  = useRef()
  const glowLightRef  = useRef()
  const coinFillRef   = useRef()
  const rollRef       = useRef(0)
  const prevPathT     = useRef(0)
  const spinRef       = useRef(0)
  const bankRef       = useRef(0)
  const targetQ       = useRef(new THREE.Quaternion())
  const camSpringPos  = useRef(new THREE.Vector3(0, 22.4, 12.8))
  const camSpringVel  = useRef(new THREE.Vector3(0, 0, 0))
  const lookSpringPos = useRef(new THREE.Vector3(0, 22, 10))
  const lookSpringVel = useRef(new THREE.Vector3(0, 0, 0))
  const fountainTimeRef = useRef(0)
  const lastPhaseRef  = useRef('opening')
  const shakeRef      = useRef(0)
  const navigate = useNavigate()
  const [splashActive, setSplashActive] = useState(false)
  const [signInVisible, setSignInVisible] = useState(false)
  const revealedRef   = useRef(false)
  const coinVisibleRef = useRef(true)

  const { camera } = useThree()
  const totalLength = useMemo(() => pathCurve.getLength(), [])

  useFrame(({ gl, clock }, delta) => {
    const dt = Math.min(delta, 0.03)
    const p     = scrollProgress.current
    const state = getScrollState(p)
    const { phase, pathT, dropT = 0, fountainT = 0 } = state

    if (!coinGroupRef.current) return

    if (!isFinite(camera.position.x)) {
      camera.position.set(0, OPEN_HEIGHT + 0.4, OPEN_Z + OPEN_CAM_DIST)
    }

    // ── Fountain timer — scroll-driven during user scroll, real-time during auto ──
    if (phase === 'fountain') {
      if (lastPhaseRef.current !== 'fountain') {
        fountainTimeRef.current = fountainT * T_FINALE
        revealedRef.current = false
        coinVisibleRef.current = true
      } else if (performance.now() - lastUserScroll.current < 200) {
        fountainTimeRef.current = fountainT * T_FINALE
      } else {
        fountainTimeRef.current += dt
      }
    }
    lastPhaseRef.current = phase

    const fountainElapsed = phase === 'fountain' ? fountainTimeRef.current : -1

    // ── Background colour ──
    if (phase === 'opening') {
      gl.setClearColor(_noon)
    } else if (phase === 'drop') {
      const t = Math.max(0, Math.min(1, dropT))
      _bgCur.lerpColors(_noon, _sky, t)
      gl.setClearColor(_bgCur)
    } else if (phase === 'fountain' && fountainElapsed >= T_ENTRY && fountainElapsed < T_ENTRY + 0.6) {
      const flashT = (fountainElapsed - T_ENTRY) / 0.6
      _bgCur.lerpColors(_sky, _flash, Math.sin(flashT * Math.PI) * 0.6)
      gl.setClearColor(_bgCur)
    } else {
      gl.setClearColor(_sky)
    }

    // ── Coin glow light ──
    if (glowLightRef.current) {
      const target = phase === 'opening' ? 9
        : phase === 'drop'     ? Math.max(0, 9 - dropT * 18)
        : phase === 'stop'     ? 2
        : phase === 'fountain' && fountainElapsed < T_SOAR ? 5 + Math.sin(clock.elapsedTime * 2.4) * 1
        : phase === 'fountain' && fountainElapsed < T_ENTRY ? 8  // brighten before dive
        : phase === 'fountain' && fountainElapsed < T_SPLASH_END ? 12 + Math.sin(clock.elapsedTime * 6) * 3  // intense during splash
        : 0
      glowLightRef.current.intensity += (target - glowLightRef.current.intensity) * Math.min(1, dt * 3)
    }

    if (coinFillRef.current) {
      const target = phase === 'opening' ? 11 : phase === 'drop' ? Math.max(0, 11 - dropT * 22) : 0
      coinFillRef.current.intensity += (target - coinFillRef.current.intensity) * Math.min(1, dt * 4)
    }

    // ── Coin position ──
    const clampedPathT = Math.max(0, Math.min(1, pathT))
    const curvePoint   = pathCurve.getPointAt(clampedPathT)
    const tangent      = pathCurve.getTangentAt(clampedPathT)

    let coinX = curvePoint.x
    let coinY = COIN_RADIUS + GROUND_Y
    let coinZ = curvePoint.z

    if (phase === 'opening') {
      coinX = 0; coinY = OPEN_HEIGHT; coinZ = OPEN_Z
    } else if (phase === 'drop') {
      const yFall = OPEN_HEIGHT * (1 - easeInCubic(dropT))
      coinX = 0; coinY = Math.max(COIN_RADIUS + GROUND_Y, yFall); coinZ = OPEN_Z
    } else if (phase === 'fountain') {
      const e = fountainElapsed
      coinVisibleRef.current = true

      if (e < T_ASCEND) {
        // Ascend — arc from path end [0,0.65,-42] up to apex [0,14,-49]
        const t = easeInOut(e / T_ASCEND)
        coinX = 0
        coinY = COIN_RADIUS + GROUND_Y + (APEX_HEIGHT - COIN_RADIUS - GROUND_Y) * t
        coinZ = PATH_END_Z + (APEX_Z - PATH_END_Z) * t
      } else if (e < T_SOAR) {
        // Soar — gentle hover at apex above fountain
        const soarT = (e - T_ASCEND) / (T_SOAR - T_ASCEND)
        const bob = Math.sin(clock.elapsedTime * 1.3) * 0.15 * (1 - soarT * 0.5)
        coinX = Math.sin(clock.elapsedTime * 0.7) * 0.15
        coinY = APEX_HEIGHT + bob
        coinZ = APEX_Z + Math.cos(clock.elapsedTime * 0.5) * 0.1
      } else if (e < T_DIVE) {
        // Wind-up — trembling before dive
        const t = (e - T_SOAR) / (T_DIVE - T_SOAR)
        const tremor = Math.sin(t * 40) * 0.06 * (1 - t) + Math.sin(t * 70) * 0.04 * (1 - t)
        coinX = tremor * 3
        coinY = APEX_HEIGHT + tremor * 6 + Math.sin(t * 50) * 0.03
        coinZ = APEX_Z + Math.cos(t * 45) * 0.03 * (1 - t)
      } else if (e < T_ENTRY) {
        // Dive — plunge from apex into water at FOUNTAIN_POS
        const t = (e - T_DIVE) / (T_ENTRY - T_DIVE)
        const arcT = easeInOut(t)
        coinX = Math.sin(t * Math.PI * 2) * 0.2
        coinY = APEX_HEIGHT + (ENTRY_HEIGHT - APEX_HEIGHT) * arcT
        coinZ = APEX_Z + (FOUNTAIN_POS.z - APEX_Z) * arcT
      } else {
        // After entry — sink below the water surface
        const postT = Math.min(1, (e - T_ENTRY) / 0.5)
        coinX = FOUNTAIN_POS.x
        coinY = ENTRY_HEIGHT - (ENTRY_HEIGHT - (-0.5)) * easeInCubic(postT)
        coinZ = FOUNTAIN_POS.z
        if (postT >= 1) coinVisibleRef.current = false
      }
    }

    coinGroupRef.current.position.set(coinX, coinY, coinZ)
    coinGroupRef.current.visible = coinVisibleRef.current

    // ── Coin rotation ──
    if (phase !== 'fountain') {
      coinGroupRef.current.scale.set(COIN_RADIUS, COIN_RADIUS, COIN_RADIUS)
      // Reset material opacity in case it was left transparent from fountain dissolve
      coinGroupRef.current.children.forEach(child => {
        if (child.material) {
          const mats = Array.isArray(child.material) ? child.material : [child.material]
          mats.forEach(m => { m.opacity = 1; m.transparent = false })
        }
      })
    }

    if (phase === 'opening') {
      coinGroupRef.current.rotation.set(-Math.PI / 2, 0, clock.elapsedTime * 0.45)
    } else if (phase === 'drop') {
      spinRef.current += dt * (8 + dropT * 14)
      coinGroupRef.current.rotation.set(spinRef.current * 0.7, spinRef.current * 0.4, Math.PI / 2)
    } else if (phase === 'fountain') {
      const e = fountainElapsed
      const ascending = e < T_ASCEND
      const soaring = e >= T_ASCEND && e < T_SOAR
      const windUp  = e >= T_SOAR && e < T_DIVE
      const diving  = e >= T_DIVE && e < T_ENTRY
      const afterEntry = e >= T_ENTRY

      if (ascending) {
        spinRef.current += dt * 1.2
        coinGroupRef.current.rotation.set(-Math.PI / 2, spinRef.current, 0)
        coinGroupRef.current.scale.set(COIN_RADIUS, COIN_RADIUS, COIN_RADIUS)
      } else if (soaring) {
        spinRef.current += dt * 0.7
        coinGroupRef.current.rotation.set(-Math.PI / 2, spinRef.current, 0)
        coinGroupRef.current.scale.set(COIN_RADIUS, COIN_RADIUS, COIN_RADIUS)
      } else if (windUp) {
        const et = e - T_SOAR
        const shake = Math.sin(et * 50) * 0.15
        coinGroupRef.current.rotation.x = -Math.PI / 2 + shake
        coinGroupRef.current.rotation.z = Math.cos(et * 40) * 0.1
        coinGroupRef.current.rotation.y += dt * 2
        coinGroupRef.current.scale.set(COIN_RADIUS, COIN_RADIUS, COIN_RADIUS)
      } else if (diving) {
        spinRef.current += dt * 12
        coinGroupRef.current.rotation.set(-Math.PI / 2 + Math.sin(e * 8) * 0.2, spinRef.current, Math.sin(e * 6) * 0.3)
        coinGroupRef.current.scale.set(COIN_RADIUS, COIN_RADIUS, COIN_RADIUS)
      } else if (afterEntry) {
        const sinkT = (e - T_ENTRY) / 0.5
        const s = COIN_RADIUS * (1 - easeInCubic(Math.min(1, sinkT)))
        coinGroupRef.current.scale.set(s, s, s)
        coinGroupRef.current.rotation.x += dt * 3
        coinGroupRef.current.rotation.y += dt * 5
      }
    } else if (phase === 'stop') {
      const t = clock.elapsedTime
      coinGroupRef.current.rotation.y += dt * 0.6
      coinGroupRef.current.rotation.x += (-0 - coinGroupRef.current.rotation.x) * dt * 2.5
      coinGroupRef.current.rotation.z += (0 - coinGroupRef.current.rotation.z) * dt * 2.5
      coinGroupRef.current.position.y = COIN_RADIUS + GROUND_Y + Math.sin(t * 1.6) * 0.10
    } else {
      const dist = totalLength * pathT
      const prev = totalLength * prevPathT.current
      const targetRoll = rollRef.current + Math.min(0.5, (dist - prev) / COIN_RADIUS)
      rollRef.current += (targetRoll - rollRef.current) * Math.min(1, dt * 8)
      prevPathT.current = pathT

      const eps = 0.01
      const t1 = Math.max(0, Math.min(1, pathT - eps))
      const t2 = Math.max(0, Math.min(1, pathT + eps))
      pathCurve.getTangentAt(t1, _tangent1)
      pathCurve.getTangentAt(t2, _tangent2)
      _normal.crossVectors(_tangent2, _up).normalize()
      const curvature = _tangent2.clone().sub(_tangent1)
      const curveDir = curvature.dot(_normal) > 0 ? 1 : -1
      const targetBank = Math.min(0.10, Math.abs(curvature.length() * 40)) * curveDir
      bankRef.current += (targetBank - bankRef.current) * Math.min(1, dt * 3)

      const axle = new THREE.Vector3().crossVectors(tangent, _up).normalize()
      const binorm = new THREE.Vector3().crossVectors(tangent, _normal).normalize()
      _q1.setFromUnitVectors(_up, axle)
      _q2.setFromAxisAngle(axle, rollRef.current)
      _qTmp.setFromAxisAngle(binorm, bankRef.current)
      targetQ.current.multiplyQuaternions(_q2, _q1)
      targetQ.current.multiply(_qTmp)
      coinGroupRef.current.quaternion.slerp(targetQ.current, Math.min(1, dt * 5))
    }

    if (phase !== 'rolling') prevPathT.current = pathT

    // ── Coin dissolve into water ──
    if (phase === 'fountain' && fountainElapsed >= T_ENTRY && fountainElapsed < T_ENTRY + 0.45) {
      const dissolveT = (fountainElapsed - T_ENTRY) / 0.45
      const opacity = 1 - easeInCubic(Math.min(1, dissolveT))
      coinGroupRef.current.children.forEach(child => {
        if (child.material) {
          const mats = Array.isArray(child.material) ? child.material : [child.material]
          mats.forEach(m => { m.transparent = true; m.opacity = opacity })
        }
      })
    }

    // ── Splash — active while timer is in splash window ──
    setSplashActive(phase === 'fountain' && fountainElapsed >= T_ENTRY + 0.45)

    // ── Camera shake ──
    if (phase === 'fountain' && fountainElapsed >= T_ENTRY + 0.45 && fountainElapsed < T_SPLASH_END + 0.45) {
      const intensity = Math.max(0, 1 - (fountainElapsed - T_ENTRY - 0.45) / (T_SPLASH_END - T_ENTRY))
      shakeRef.current += (intensity * 0.3 - shakeRef.current) * Math.min(1, dt * 8)
    } else {
      shakeRef.current *= 0.95
    }

    // ── Reveal — one-shot callback, sign-in stays visible once shown ──
    if (phase === 'fountain' && fountainElapsed >= T_REVEAL && !revealedRef.current) {
      revealedRef.current = true
      setSignInVisible(true)
      onReveal?.()
    }

    // ── Camera ──
    const coinPos = coinGroupRef.current.position

    if (phase === 'opening') {
      _camPos.set(0, OPEN_HEIGHT + 0.4, OPEN_Z + OPEN_CAM_DIST)
      _camTgt.set(0, OPEN_HEIGHT, OPEN_Z)
      vecSpring(camSpringPos.current, camSpringVel.current, _camPos, 10, 6.3, dt)
      vecSpring(lookSpringPos.current, lookSpringVel.current, _camTgt, 10, 6.3, dt)
    } else if (phase === 'drop') {
      _camPos.set(
        coinPos.x + 1.5,
        coinPos.y + 6,
        coinPos.z + 12
      )
      _camTgt.set(coinPos.x, coinPos.y + 0.5, coinPos.z)
      vecSpring(camSpringPos.current, camSpringVel.current, _camPos, 10, 6, dt)
      vecSpring(lookSpringPos.current, lookSpringVel.current, _camTgt, 10, 6, dt)
    } else if (phase === 'fountain') {
      const e = fountainElapsed

      if (e < T_ASCEND) {
        // Ascend — follow coin from behind as it arcs up, gently pull back
        const t = easeInOut(e / T_ASCEND)
        _camPos.set(
          coinPos.x + 1.5,
          coinPos.y + 5,
          coinPos.z + 10 + t * 6
        )
        _camTgt.set(coinPos.x, coinPos.y + 0.5, coinPos.z)
      } else if (e < T_SOAR) {
        // Soar — wide shot relative to coin
        const prog = (e - T_ASCEND) / (T_SOAR - T_ASCEND)
        _camPos.set(
          coinPos.x + 1.5 - prog * 1.5,
          coinPos.y - 4 - prog * 1,
          coinPos.z + 27 - prog * 2
        )
        _camTgt.set(coinPos.x, coinPos.y - 1, coinPos.z)
      } else if (e < T_DIVE) {
        // Wind-up — push in toward coin
        const prog = (e - T_SOAR) / (T_DIVE - T_SOAR)
        _camPos.set(
          coinPos.x,
          coinPos.y - 5 - prog * 1.5,
          coinPos.z + 25 - prog * 3
        )
        _camTgt.set(coinPos.x, coinPos.y - 1 - prog * 2, coinPos.z - prog * 2)
      } else if (e < T_ENTRY) {
        // Dive — follow the coin arc down into water
        const prog = (e - T_DIVE) / (T_ENTRY - T_DIVE)
        const camH = coinPos.y + 4 + Math.sin(prog * Math.PI) * 3
        const camZ = coinPos.z + 12 - prog * 5
        _camPos.set(0.5, camH, camZ)
        _camTgt.set(coinPos.x, coinPos.y + 0.5, coinPos.z)
      } else if (e < T_SPLASH_END) {
        // Splash — close up with shake
        const shakeX = (Math.random() - 0.5) * shakeRef.current
        const shakeY = (Math.random() - 0.5) * shakeRef.current
        _camPos.set(shakeX, 4.5 + shakeY, FOUNTAIN_POS.z + 26)
        _camTgt.set(0, ENTRY_HEIGHT, FOUNTAIN_POS.z)
      } else if (e < T_REVEAL) {
        // Drip — slow pull back
        const prog = (e - T_SPLASH_END) / (T_REVEAL - T_SPLASH_END)
        _camPos.set(0, 4 + prog * 1, FOUNTAIN_POS.z + 30)
        _camTgt.set(0, 8 + prog * 2, FOUNTAIN_POS.z)
      } else {
        // Reveal — final position: centered, pulled back, looking up at OVRE
        const prog = Math.min(1, (e - T_REVEAL) / (T_FINALE - T_REVEAL))
        _camPos.set(0, 4.5, FOUNTAIN_POS.z + 34)
        _camTgt.set(0, 13, FOUNTAIN_POS.z)
      }
      vecSpring(camSpringPos.current, camSpringVel.current, _camPos, 6, 5, dt)
      vecSpring(lookSpringPos.current, lookSpringVel.current, _camTgt, 6, 5, dt)
    } else {
      let camY = 5, camBack = 10, lookY = 1.0
      if (phase === 'stop') { camY = 4; camBack = 8.5; lookY = 0.6 }

      const backDir = tangent.clone().negate().normalize()
      _camPos.set(
        coinPos.x + backDir.x * camBack + 1.5,
        coinPos.y + camY,
        coinPos.z + backDir.z * camBack,
      )
      _camTgt.set(coinPos.x, coinPos.y + lookY, coinPos.z)
      vecSpring(camSpringPos.current, camSpringVel.current, _camPos, 6, 5, dt)
      vecSpring(lookSpringPos.current, lookSpringVel.current, _camTgt, 6, 5, dt)
    }

    camera.position.copy(camSpringPos.current)
    camera.lookAt(lookSpringPos.current)
  })

  return (
    <>
      <ambientLight intensity={1.3} color="#d0e8ff" />

      <directionalLight
        position={[10, 20, 8]}
        intensity={3.5}
        color="#fff8e8"
        castShadow
        shadow-mapSize={[1024, 1024]}
        shadow-camera-far={100}
        shadow-camera-left={-40}
        shadow-camera-right={40}
        shadow-camera-top={40}
        shadow-camera-bottom={-55}
        shadow-bias={-0.001}
      />

      <directionalLight position={[-6, 10, -12]} intensity={0.8} color="#a8d8ff" />
      <directionalLight position={[0, -5, 5]} intensity={0.3} color="#ffeecc" />

      <pointLight
        ref={coinFillRef}
        color="#ffe8a0"
        intensity={0}
        distance={28}
        decay={1.2}
        position={[0, OPEN_HEIGHT, OPEN_Z + 7]}
      />

      <group ref={coinGroupRef} rotation={[0, 0, Math.PI / 2]} scale={COIN_RADIUS}>
        <NewCoin />
        <pointLight ref={glowLightRef} color="#f5c842" intensity={0} distance={22} decay={1.6} />
      </group>

      <SplashSystem active={splashActive} position={[FOUNTAIN_POS.x, ENTRY_HEIGHT, FOUNTAIN_POS.z]} />

      {/* Sign-in panel — 3D-positioned at the coin's entry point */}
      {signInVisible && (
        <Html
          position={[FOUNTAIN_POS.x, ENTRY_HEIGHT + 4, FOUNTAIN_POS.z]}
          center
          style={{ pointerEvents: 'none' }}
        >
          <div style={{
            animation: 'fountainReveal 1.2s cubic-bezier(0.16,1,0.3,1) both',
            display: 'flex', flexDirection: 'column',
            alignItems: 'center', gap: '1.6rem',
          }}>
            <h1 style={{
              fontFamily: "'Newsreader', 'Georgia', serif", fontSize: '4.2rem',
              color: '#fff', fontWeight: 400, letterSpacing: '-0.02em',
              textShadow: '0 2px 30px rgba(0,0,0,0.5)',
              margin: 0,
            }}>
              OVRE
            </h1>
            <div style={{ display: 'flex', gap: '1.4rem', pointerEvents: 'auto' }}>
              <button
                onClick={() => navigate('/signin')}
                style={{
                  fontFamily: "'JetBrains Mono', 'Consolas', monospace", fontSize: '1.1rem',
                  padding: '1.1rem 3rem', borderRadius: '2.4rem',
                  background: '#fff', color: '#111', border: '2px solid #111',
                  cursor: 'pointer', fontWeight: 600,
                  letterSpacing: '0.04em', textTransform: 'uppercase',
                  transition: 'transform 0.2s, box-shadow 0.2s',
                }}
                onMouseEnter={e => { e.currentTarget.style.transform = 'scale(1.06)'; e.currentTarget.style.boxShadow = '0 6px 32px rgba(0,0,0,0.3)' }}
                onMouseLeave={e => { e.currentTarget.style.transform = 'scale(1)'; e.currentTarget.style.boxShadow = 'none' }}
              >
                Start Tracking
              </button>
            </div>
            <p style={{
              fontFamily: "'Inter','SF Pro',system-ui,sans-serif", fontSize: '1.8rem',
              color: '#ffffff', letterSpacing: '0.02em', fontWeight: 800,
              marginTop: '1.6rem', whiteSpace: 'nowrap',
              textShadow: '0 2px 24px rgba(0,0,0,0.5)',
            }}>
              Research without the noise.
            </p>
          </div>
        </Html>
      )}

      <CloudSystem />
      <BirdSystem />
      <ParkEnvironment />
    </>
  )
}

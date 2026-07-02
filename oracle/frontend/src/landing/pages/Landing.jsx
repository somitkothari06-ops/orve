import { useRef, useEffect, useState } from 'react'
import { Canvas } from '@react-three/fiber'
import { Nav } from '../components/Nav'
import { ChapterOverlay } from '../components/ChapterOverlay'
import { LiveScene } from '../three/CinematicScene'
import { useScrollProgress } from '../hooks/useScrollProgress'
import LandingStyles from '../LandingStyles'
import { Link } from 'react-router-dom'

function MobileGate() {
  return (
    <div className="landing-root" style={{
      minHeight: '100vh',
      background: '#0a0a0a',
      display: 'flex',
      flexDirection: 'column',
      alignItems: 'center',
      justifyContent: 'center',
      padding: '3rem 2.4rem',
      textAlign: 'center',
    }}>
      <p style={{
        fontFamily: 'var(--mono)',
        fontSize: '1.1rem',
        letterSpacing: '0.2em',
        color: '#f5c842',
        textTransform: 'uppercase',
        marginBottom: '2rem',
      }}>OVRE</p>

      <div style={{ fontSize: '3.2rem', marginBottom: '2.4rem' }}>💻</div>

      <h1 style={{
        fontFamily: 'var(--sans)',
        fontSize: '2.8rem',
        fontWeight: 700,
        color: '#fff',
        lineHeight: 1.1,
        letterSpacing: '-0.03em',
        marginBottom: '1.6rem',
      }}>
        Built for<br />big screens.
      </h1>

      <p style={{
        fontFamily: 'var(--sans)',
        fontSize: '1.4rem',
        color: 'rgba(255,255,255,0.45)',
        lineHeight: 1.6,
        maxWidth: '28rem',
        marginBottom: '3.6rem',
      }}>
        OVRE is a research and valuation tool designed for desktop. Open it on your laptop to get the full experience.
      </p>

      <Link
        to="/signin"
        style={{
          fontFamily: "'Inter','SF Pro',system-ui,sans-serif",
          fontSize: '1rem',
          fontWeight: 600,
          letterSpacing: '0.06em',
          textTransform: 'uppercase',
          color: '#fff',
          background: '#111',
          padding: '1rem 2.4rem',
          borderRadius: '3rem',
          border: '2px solid #111',
          textDecoration: 'none',
        }}
      >
        Start Tracking
      </Link>
    </div>
  )
}

// Chapter progress dots (right edge)
function ChapterDots({ scrollProgress }) {
  const dotsRef = useRef([])
  const rafRef = useRef(null)

  const BOUNDARIES = [0.10, 0.35, 0.47, 0.65, 0.80, 0.96]

  useEffect(() => {
    function tick() {
      const p = scrollProgress.current
      let active = 0
      for (let i = BOUNDARIES.length - 1; i >= 0; i--) {
        if (p >= BOUNDARIES[i]) { active = i + 1; break }
      }
      dotsRef.current.forEach((d, i) => {
        if (!d) return
        const isActive = i === active
        d.style.opacity = isActive ? '1' : '0.25'
        d.style.background = isActive ? '#f5c842' : 'rgba(255,255,255,0.5)'
        d.style.transform = `scale(${isActive ? 1.5 : 1})`
      })
      rafRef.current = requestAnimationFrame(tick)
    }
    rafRef.current = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(rafRef.current)
  }, [scrollProgress])

  return (
    <div style={{
      position: 'fixed', right: '2.8rem', top: '50%',
      transform: 'translateY(-50%)', zIndex: 50,
      display: 'flex', flexDirection: 'column', gap: '1.2rem',
      pointerEvents: 'none',
    }}>
      {Array.from({ length: 7 }, (_, i) => (
        <div key={i} ref={el => dotsRef.current[i] = el} style={{
          width: '5px', height: '5px', borderRadius: '50%',
          background: 'rgba(255,255,255,0.5)', opacity: 0.25,
          transition: 'all 0.3s cubic-bezier(0.16,1,0.3,1)',
        }} />
      ))}
    </div>
  )
}

function DesktopLanding() {
  const { progress: scrollProgress, lastUserScroll, autoActive } = useScrollProgress()
  return (
    <div className="landing-root" style={{ background: '#6ec6f0', minHeight: '100vh', position: 'relative' }}>
      <LandingStyles />
      {/* Fixed 3D canvas — the park scene */}
      <div style={{ position: 'fixed', inset: 0, zIndex: 0, background: '#6ec6f0' }}>
        <Canvas
          camera={{ position: [0, 22.4, 12.8], fov: 50, near: 0.1, far: 200 }}
          shadows
          gl={{
            antialias: true,
            alpha: false,
            powerPreference: 'low-power',
            toneMapping: 3,
            toneMappingExposure: 1.1,
          }}
          onCreated={({ gl }) => {
            gl.setClearColor('#6ec6f0')
            gl.domElement.addEventListener('webglcontextlost', (e) => {
              e.preventDefault()
            })
          }}
        >
          <LiveScene scrollProgress={scrollProgress} lastUserScroll={lastUserScroll} autoActive={autoActive} onReveal={() => {}} />
        </Canvas>
      </div>

      {/* Film grain */}
      <div className="noise" style={{ opacity: 0.015 }} />

      {/* Navigation */}
      <Nav />

      {/* Chapter overlay */}
      <ChapterOverlay scrollProgress={scrollProgress} />

      {/* Chapter progress dots */}
      <ChapterDots scrollProgress={scrollProgress} />

      {/* Sign-in overlay — now rendered inside 3D scene via Html */}
      {/* Keeping animation keyframes below for the 3D panel */}

      {/* Animation keyframes */}
      <style>{`
        @keyframes fountainReveal {
          0% { opacity: 0; transform: translateY(24px); }
          100% { opacity: 1; transform: translateY(0); }
        }
      `}</style>

      {/* Scroll spacer */}
      <div style={{ height: '1000vh', position: 'relative', zIndex: 2, pointerEvents: 'none' }} />
    </div>
  )
}

export default function Landing() {
  const isMobile = typeof window !== 'undefined' && window.innerWidth < 768
  return isMobile ? <MobileGate /> : <DesktopLanding />
}

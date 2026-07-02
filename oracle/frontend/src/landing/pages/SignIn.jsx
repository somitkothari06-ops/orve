import { useState, useRef, useMemo } from 'react'
import { useNavigate } from 'react-router-dom'
import { Canvas, useFrame } from '@react-three/fiber'
import { Environment } from '@react-three/drei'
import * as THREE from 'three'
import { Nav } from '../components/Nav'
import LandingStyles from '../LandingStyles'
import { supabase } from '../../lib/supabase'

function SignInParticles() {
  const { geometry, material } = useMemo(() => {
    const count = 200
    const pos = new Float32Array(count * 3)
    for (let i = 0; i < count; i++) {
      pos[i * 3] = (Math.random() - 0.5) * 18
      pos[i * 3 + 1] = (Math.random() - 0.5) * 10
      pos[i * 3 + 2] = (Math.random() - 0.5) * 8
    }
    const g = new THREE.BufferGeometry()
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3))
    const m = new THREE.PointsMaterial({
      color: '#c8a45a', size: 0.015, transparent: true, opacity: 0.25,
      sizeAttenuation: true, depthWrite: false, blending: THREE.AdditiveBlending,
    })
    return { geometry: g, material: m }
  }, [])

  useFrame(() => {
    const pos = geometry.attributes.position
    for (let i = 0; i < 200; i++) {
      const y = pos.getY(i)
      pos.setY(i, y + 0.001)
      if (y > 5) pos.setY(i, -5)
    }
    pos.needsUpdate = true
  })

  return <points geometry={geometry} material={material} />
}

function webglSupported() {
  try {
    const c = document.createElement('canvas')
    return !!(c.getContext('webgl2') || c.getContext('webgl'))
  } catch { return false }
}

function Background() {
  const [active, setActive] = useState(() => webglSupported())
  if (!active) return null
  return (
    <Canvas
      camera={{ position: [0, 0, 8], fov: 40 }}
      gl={{ alpha: false, antialias: false, powerPreference: 'low-power' }}
      onCreated={({ gl }) => {
        gl.setClearColor('#020100')
        gl.domElement.addEventListener('webglcontextlost', e => { e.preventDefault(); setActive(false) })
      }}
      style={{ position: 'absolute', inset: 0, width: '100%', height: '100%' }}
    >
      <ambientLight intensity={0.1} />
      <pointLight position={[0, 4, 4]} intensity={1} color="#c8a45a" />
      <Environment preset="studio" />
      <SignInParticles />
    </Canvas>
  )
}

function InputField({ label, type, value, onChange, placeholder }) {
  const [focused, setFocused] = useState(false)
  return (
    <div style={{ marginBottom: '1.6rem' }}>
      <label style={{
        display: 'block',
        fontFamily: 'var(--mono)',
        fontSize: '0.75rem',
        letterSpacing: '0.15em',
        textTransform: 'uppercase',
        color: focused ? 'var(--gold)' : 'var(--ink-30)',
        marginBottom: '0.5rem',
        transition: 'color 0.2s ease',
      }}>
        {label}
      </label>
      <input
        type={type}
        value={value}
        onChange={onChange}
        placeholder={placeholder}
        className="signin-input"
        style={{ borderBottomColor: focused ? 'var(--gold)' : undefined }}
        onFocus={() => setFocused(true)}
        onBlur={() => setFocused(false)}
      />
    </div>
  )
}

export default function SignIn() {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const [googleLoading, setGoogleLoading] = useState(false)
  const [error, setError] = useState('')
  const [forgotMode, setForgotMode] = useState(false)
  const [forgotSent, setForgotSent] = useState(false)
  const navigate = useNavigate()

  async function handleSubmit(e) {
    e.preventDefault()
    if (!email) { setError('Email is required'); return }
    if (!forgotMode && !password) { setError('Password is required'); return }
    setLoading(true)
    setError('')
    try {
      if (forgotMode) {
        const { error: err } = await supabase.auth.resetPasswordForEmail(email)
        if (err) throw err
        setForgotSent(true)
      } else {
        const { error: err } = await supabase.auth.signInWithPassword({ email, password })
        if (err) throw err
        navigate('/app', { replace: true })
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  async function handleGoogle() {
    setError('')
    setGoogleLoading(true)
    const { error: err } = await supabase.auth.signInWithOAuth({
      provider: 'google',
      options: { redirectTo: `${window.location.origin}/app` },
    })
    if (err) {
      setError(err.message)
      setGoogleLoading(false)
    }
  }

  return (
    <div className="landing-root" style={{ background: '#000', minHeight: '100vh', position: 'relative', overflow: 'hidden' }}>
      <LandingStyles />

      <div style={{ position: 'fixed', inset: 0, zIndex: 0, background: 'radial-gradient(ellipse at 60% 40%, #1a1200 0%, #020100 70%)' }}>
        <Background />
      </div>

      <div style={{
        position: 'fixed', inset: 0, zIndex: 1, pointerEvents: 'none',
        background: 'radial-gradient(ellipse at center, transparent 30%, rgba(0,0,0,0.75) 100%)',
      }} />

      <div className="noise" />
      <Nav />

      <div style={{
        position: 'relative', zIndex: 10,
        minHeight: '100vh',
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        padding: '6rem 2rem',
      }}>
        <div style={{ width: '100%', maxWidth: '360px' }}>

          {/* Header */}
          <p style={{
            fontFamily: 'var(--mono)', fontSize: '0.7rem', letterSpacing: '0.2em',
            textTransform: 'uppercase', color: 'var(--gold)', marginBottom: '0.8rem',
          }}>OVRE</p>
          <h1 style={{
            fontFamily: 'var(--sans)', fontSize: '2rem', fontWeight: 700,
            letterSpacing: '-0.02em', color: 'var(--ink)', marginBottom: '0.4rem', lineHeight: 1.1,
          }}>
            {forgotMode ? 'Reset password' : 'Sign in'}
          </h1>
          <p style={{ fontFamily: 'var(--mono)', fontSize: '0.8rem', color: 'var(--ink-30)', marginBottom: '2.4rem', letterSpacing: '0.04em' }}>
            Oracle Research & Valuation Engine
          </p>

          {/* Error */}
          {error && (
            <div style={{
              padding: '0.8rem 1rem', marginBottom: '1.2rem',
              border: '1px solid rgba(255,69,58,0.3)', background: 'rgba(255,69,58,0.07)',
              fontFamily: 'var(--mono)', fontSize: '0.78rem', color: '#ff453a', letterSpacing: '0.03em',
            }}>
              {error}
            </div>
          )}

          {/* Forgot sent */}
          {forgotSent ? (
            <div style={{
              padding: '1rem', border: '1px solid rgba(52,199,89,0.3)', background: 'rgba(52,199,89,0.05)',
              fontFamily: 'var(--mono)', fontSize: '0.8rem', color: '#34c759', letterSpacing: '0.03em', lineHeight: 1.6,
              marginBottom: '1.2rem',
            }}>
              Reset link sent — check your email.
              <br />
              <button type="button" onClick={() => { setForgotMode(false); setForgotSent(false) }}
                style={{ background: 'none', border: 'none', color: 'var(--ink-30)', fontFamily: 'var(--mono)', fontSize: '0.78rem', cursor: 'pointer', marginTop: '0.6rem', padding: 0 }}>
                ← Back to sign in
              </button>
            </div>
          ) : (
            <form onSubmit={handleSubmit}>
              <InputField label="Email" type="email" value={email} onChange={e => setEmail(e.target.value)} placeholder="you@example.com" />
              {!forgotMode && (
                <InputField label="Password" type="password" value={password} onChange={e => setPassword(e.target.value)} placeholder="••••••••" />
              )}

              <button
                type="submit"
                disabled={loading}
                style={{
                  width: '100%', padding: '0.85rem',
                  background: loading ? 'rgba(255,255,255,0.5)' : '#fff',
                  color: '#111',
                  fontFamily: "'Inter',system-ui,sans-serif", fontSize: '0.85rem', fontWeight: 600,
                  letterSpacing: '0.06em', textTransform: 'uppercase',
                  border: '2px solid #fff', cursor: loading ? 'not-allowed' : 'pointer',
                  marginTop: '0.8rem', marginBottom: '0.8rem',
                  display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.6rem',
                }}
              >
                {loading
                  ? <><span style={{ width: 12, height: 12, border: '2px solid rgba(0,0,0,0.2)', borderTopColor: '#000', borderRadius: '50%', display: 'inline-block', animation: 'spin 0.7s linear infinite' }} /> Processing</>
                  : forgotMode ? 'Send reset link' : 'Sign in'
                }
              </button>

              {!forgotMode && (
                <>
                  {/* Divider */}
                  <div style={{ display: 'flex', alignItems: 'center', gap: '1rem', margin: '1rem 0' }}>
                    <div style={{ flex: 1, height: '1px', background: 'rgba(255,255,255,0.1)' }} />
                    <span style={{ fontFamily: 'var(--mono)', fontSize: '0.7rem', color: 'var(--ink-30)', letterSpacing: '0.1em' }}>OR</span>
                    <div style={{ flex: 1, height: '1px', background: 'rgba(255,255,255,0.1)' }} />
                  </div>

                  {/* Google */}
                  <button
                    type="button"
                    onClick={handleGoogle}
                    disabled={googleLoading}
                    style={{
                      width: '100%', padding: '0.85rem',
                      background: googleLoading ? '#e8e8e8' : '#fff',
                      border: '2px solid #fff', color: '#111',
                      fontFamily: "'Inter',system-ui,sans-serif", fontSize: '0.85rem', fontWeight: 500,
                      cursor: googleLoading ? 'not-allowed' : 'pointer',
                      display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.7rem',
                      marginBottom: '1.6rem',
                    }}
                  >
                    {googleLoading
                      ? <><span style={{ width: 12, height: 12, border: '2px solid rgba(0,0,0,0.2)', borderTopColor: '#111', borderRadius: '50%', display: 'inline-block', animation: 'spin 0.7s linear infinite' }} /> Redirecting…</>
                      : <>
                          <svg width="16" height="16" viewBox="0 0 24 24">
                            <path d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" fill="#4285F4"/>
                            <path d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" fill="#34A853"/>
                            <path d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" fill="#FBBC05"/>
                            <path d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" fill="#EA4335"/>
                          </svg>
                          Continue with Google
                        </>
                    }
                  </button>
                </>
              )}

              {/* Footer links */}
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
                {!forgotMode && (
                  <button type="button" onClick={() => { setForgotMode(true); setError('') }}
                    style={{ background: 'none', border: 'none', color: 'var(--ink-30)', fontFamily: 'var(--mono)', fontSize: '0.75rem', letterSpacing: '0.05em', cursor: 'pointer', textAlign: 'left', padding: 0 }}>
                    Forgot password?
                  </button>
                )}
                {forgotMode && (
                  <button type="button" onClick={() => { setForgotMode(false); setError('') }}
                    style={{ background: 'none', border: 'none', color: 'var(--ink-30)', fontFamily: 'var(--mono)', fontSize: '0.75rem', letterSpacing: '0.05em', cursor: 'pointer', textAlign: 'left', padding: 0 }}>
                    ← Back to sign in
                  </button>
                )}
              </div>
            </form>
          )}
        </div>
      </div>

      <style>{`
        @keyframes spin { to { transform: rotate(360deg); } }
      `}</style>
    </div>
  )
}

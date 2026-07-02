import { useState, useRef, useMemo } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { motion, AnimatePresence } from 'motion/react'
import { Canvas, useFrame } from '@react-three/fiber'
import { Environment } from '@react-three/drei'
import * as THREE from 'three'
import { Nav } from '../components/Nav'
import LandingStyles from '../LandingStyles'
import { supabase } from '../../lib/supabase'

const ease = [0.16, 1, 0.3, 1]


// Minimal floating particle background for sign-in
function SignInParticles() {
  const ref = useRef()
  const time = useRef(0)

  const { geometry, material } = useMemo(() => {
    const count = 200
    const pos = new Float32Array(count * 3)
    const phases = new Float32Array(count)
    for (let i = 0; i < count; i++) {
      pos[i * 3] = (Math.random() - 0.5) * 18
      pos[i * 3 + 1] = (Math.random() - 0.5) * 10
      pos[i * 3 + 2] = (Math.random() - 0.5) * 8
      phases[i] = Math.random() * Math.PI * 2
    }
    const g = new THREE.BufferGeometry()
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3))
    g.setAttribute('phase', new THREE.BufferAttribute(phases, 1))
    const m = new THREE.PointsMaterial({
      color: '#c8a45a',
      size: 0.015,
      transparent: true,
      opacity: 0.25,
      sizeAttenuation: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
    })
    return { geometry: g, material: m }
  }, [])

  useFrame((_, delta) => {
    time.current += delta
    const pos = geometry.attributes.position
    for (let i = 0; i < 200; i++) {
      const y = pos.getY(i)
      pos.setY(i, y + 0.001)
      if (y > 5) pos.setY(i, -5)
    }
    pos.needsUpdate = true
  })

  return <points ref={ref} geometry={geometry} material={material} />
}

function webglSupported() {
  try {
    const canvas = document.createElement('canvas')
    return !!(canvas.getContext('webgl2') || canvas.getContext('webgl'))
  } catch { return false }
}

function SignIn3DBackground() {
  const [active, setActive] = useState(() => webglSupported())

  if (!active) return null

  return (
    <Canvas
      camera={{ position: [0, 0, 8], fov: 40 }}
      gl={{ alpha: false, antialias: false, toneMapping: 3, toneMappingExposure: 0.8, powerPreference: 'low-power' }}
      onCreated={({ gl }) => {
        gl.setClearColor('#020100')
        gl.domElement.addEventListener('webglcontextlost', (e) => {
          e.preventDefault()
          setActive(false)
        })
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
    <div style={{ marginBottom: '3.2rem' }}>
      <label style={{
        display: 'block',
        fontFamily: 'var(--mono)',
        fontSize: '0.9rem',
        letterSpacing: '0.15em',
        textTransform: 'uppercase',
        color: focused ? 'var(--gold)' : 'var(--ink-30)',
        marginBottom: '0.8rem',
        transition: 'color 0.3s ease',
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
  const [searchParams] = useSearchParams()
  const [mode, setMode] = useState(searchParams.get('mode') === 'signin' ? 'signin' : 'signup')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [name, setName] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState(false)
  const navigate = useNavigate()

  async function handleSubmit(e) {
    e.preventDefault()
    if (!email) { setError('Email is required'); return }
    if (mode !== 'forgot' && !password) { setError('Password is required'); return }

    setLoading(true)
    setError('')

    try {
      if (mode === 'signin') {
        const { error: authError } = await supabase.auth.signInWithPassword({ email, password })
        if (authError) throw authError
        navigate('/app', { replace: true })
        return
      } else if (mode === 'signup') {
        const { error: authError } = await supabase.auth.signUp({
          email, password,
          options: { data: { full_name: name } },
        })
        if (authError) throw authError
        setSuccess(true)
      } else {
        const { error: authError } = await supabase.auth.resetPasswordForEmail(email)
        if (authError) throw authError
        setSuccess(true)
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const titles = {
    signin: 'Sign in',
    signup: 'Get access',
    forgot: 'Reset password',
  }

  const subtitles = {
    signin: 'Oracle Research & Valuation Engine',
    signup: 'Join the OVRE private beta',
    forgot: 'We\'ll send a reset link',
  }

  return (
    <div className="landing-root" style={{ background: '#000', minHeight: '100vh', position: 'relative', overflow: 'hidden' }}>
      <LandingStyles />
      {/* 3D background — CSS gradient is always present as fallback */}
      <div style={{ position: 'fixed', inset: 0, zIndex: 0, background: 'radial-gradient(ellipse at 60% 40%, #1a1200 0%, #020100 70%)' }}>
        <SignIn3DBackground />
      </div>

      {/* Vignette */}
      <div style={{
        position: 'fixed',
        inset: 0,
        zIndex: 1,
        background: 'radial-gradient(ellipse at center, transparent 30%, rgba(0,0,0,0.8) 100%)',
        pointerEvents: 'none',
      }} />

      <div className="noise" />

      <Nav />

      {/* Form container */}
      <div style={{
        position: 'relative',
        zIndex: 10,
        minHeight: '100vh',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: '8rem 2rem',
      }}>
        <AnimatePresence mode="wait">
          <motion.div
            key={mode}
            initial={{ opacity: 1, y: 0 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -16 }}
            transition={{ duration: 0.5, ease }}
            style={{ width: '100%', maxWidth: '44rem' }}
          >
            {/* Header */}
            <motion.div
              initial={{ opacity: 1, y: 0 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.6, ease, delay: 0.1 }}
              style={{ marginBottom: '5.6rem' }}
            >
              <p className="label" style={{ marginBottom: '1.6rem', color: 'var(--gold)' }}>
                OVRE
              </p>
              <h1 style={{
                fontFamily: 'var(--sans)',
                fontSize: '3.2rem',
                fontWeight: 700,
                letterSpacing: '-0.03em',
                color: 'var(--ink)',
                marginBottom: '1rem',
                lineHeight: 1,
              }}>
                {titles[mode]}
              </h1>
              <p className="body-text" style={{ fontSize: '1.4rem' }}>
                {subtitles[mode]}
              </p>
            </motion.div>

            {/* Success state */}
            <AnimatePresence>
              {success && (
                <motion.div
                  initial={{ opacity: 1, y: 0 }}
                  animate={{ opacity: 1, y: 0 }}
                  style={{
                    padding: '2.4rem',
                    border: '1px solid rgba(52,199,89,0.3)',
                    background: 'rgba(52,199,89,0.05)',
                    marginBottom: '3.2rem',
                    fontFamily: 'var(--mono)',
                    fontSize: '1.2rem',
                    color: '#34c759',
                    letterSpacing: '0.04em',
                    lineHeight: 1.7,
                  }}
                >
                  {mode === 'forgot' && "Reset link sent — check your email."}
                  {mode === 'signin' && "Signing you in…"}
                  {mode === 'signup' && "Account created! Check your email to confirm, then sign in."}
                </motion.div>
              )}
            </AnimatePresence>

            {/* Error state */}
            <AnimatePresence>
              {error && (
                <motion.div
                  initial={{ opacity: 1, y: 0 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0 }}
                  style={{
                    padding: '1.6rem 2rem',
                    border: '1px solid rgba(255,69,58,0.3)',
                    background: 'rgba(255,69,58,0.05)',
                    marginBottom: '2.4rem',
                    fontFamily: 'var(--mono)',
                    fontSize: '1.1rem',
                    color: '#ff453a',
                    letterSpacing: '0.04em',
                  }}
                >
                  {error}
                </motion.div>
              )}
            </AnimatePresence>

            {/* Form */}
            {!success && (
              <motion.form
                onSubmit={handleSubmit}
                initial={{ opacity: 1, y: 0 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.6, ease, delay: 0.2 }}
              >
                {mode === 'signup' && (
                  <InputField
                    label="Full name"
                    type="text"
                    value={name}
                    onChange={e => setName(e.target.value)}
                    placeholder="Your name"
                  />
                )}
                <InputField
                  label="Email"
                  type="email"
                  value={email}
                  onChange={e => setEmail(e.target.value)}
                  placeholder="analyst@fund.com"
                />
                {mode !== 'forgot' && (
                  <InputField
                    label="Password"
                    type="password"
                    value={password}
                    onChange={e => setPassword(e.target.value)}
                    placeholder="••••••••"
                  />
                )}

                {/* Submit button */}
                <motion.button
                  type="submit"
                  disabled={loading}
                  whileHover={!loading ? { opacity: 0.88 } : {}}
                  whileTap={!loading ? { scale: 0.98 } : {}}
                  style={{
                    width: '100%',
                    padding: '1.8rem',
                    background: loading ? 'rgba(255,255,255,0.6)' : '#111',
                    color: '#fff',
                    fontFamily: "'Inter','SF Pro',system-ui,sans-serif",
                    fontSize: '1.3rem',
                    fontWeight: 600,
                    letterSpacing: '0.08em',
                    textTransform: 'uppercase',
                    border: '2px solid #111',
                    cursor: loading ? 'not-allowed' : 'pointer',
                    transition: 'background 0.3s ease',
                    marginBottom: '3.2rem',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    gap: '1rem',
                  }}
                >
                  {loading ? (
                    <>
                      <span style={{ width: 16, height: 16, border: '2px solid rgba(0,0,0,0.3)', borderTopColor: '#000', borderRadius: '50%', display: 'inline-block', animation: 'spin 0.8s linear infinite' }} />
                      Processing
                    </>
                  ) : (
                    { signin: 'Sign in', signup: 'Request access', forgot: 'Send reset link' }[mode]
                  )}
                </motion.button>

                {/* Divider */}
                {mode !== 'forgot' && (
                  <div style={{ display: 'flex', alignItems: 'center', gap: '2rem', marginBottom: '3.2rem' }}>
                    <div style={{ flex: 1, height: '1px', background: 'var(--ink-10)' }} />
                    <span style={{ fontFamily: 'var(--mono)', fontSize: '0.9rem', color: 'var(--ink-30)', letterSpacing: '0.1em' }}>OR</span>
                    <div style={{ flex: 1, height: '1px', background: 'var(--ink-10)' }} />
                  </div>
                )}

                {/* Google OAuth placeholder */}
                {mode !== 'forgot' && (
                  <motion.button
                    type="button"
                    onClick={async () => {
                      setError('')
                      setLoading(true)
                      const { error: oauthError } = await supabase.auth.signInWithOAuth({
                        provider: 'google',
                        options: { redirectTo: `${window.location.origin}/app` },
                      })
                      if (oauthError) {
                        setError(oauthError.message)
                        setLoading(false)
                      }
                    }}
                    whileHover={{ opacity: 0.88 }}
                    style={{
                      width: '100%',
                      padding: '1.6rem',
                      background: '#fff',
                      border: '2px solid #111',
                      color: '#111',
                      fontFamily: 'var(--sans)',
                      fontSize: '1.3rem',
                      fontWeight: 500,
                      cursor: 'pointer',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      gap: '1.2rem',
                      marginBottom: '4rem',
                      transition: 'border-color 0.2s ease',
                    }}
                  >
                    <svg width="18" height="18" viewBox="0 0 24 24">
                      <path d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" fill="#4285F4"/>
                      <path d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" fill="#34A853"/>
                      <path d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" fill="#FBBC05"/>
                      <path d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" fill="#EA4335"/>
                    </svg>
                    Continue with Google
                  </motion.button>
                )}

                {/* Mode switchers */}
                <div style={{ display: 'flex', flexDirection: 'column', gap: '1.2rem' }}>
                  {mode === 'signin' && (
                    <>
                      <button type="button" onClick={() => { setMode('forgot'); setError('') }}
                        style={{ background: 'none', border: 'none', color: 'var(--ink-30)', fontFamily: 'var(--mono)', fontSize: '1.1rem', letterSpacing: '0.05em', cursor: 'pointer', textAlign: 'left', padding: 0, transition: 'color 0.2s ease' }}
                        onMouseEnter={e => e.target.style.color = 'var(--ink-50)'}
                        onMouseLeave={e => e.target.style.color = 'var(--ink-30)'}
                      >
                        Forgot password?
                      </button>
                      <button type="button" onClick={() => { setMode('signup'); setError('') }}
                        style={{ background: 'none', border: 'none', color: 'var(--ink-30)', fontFamily: 'var(--mono)', fontSize: '1.1rem', letterSpacing: '0.05em', cursor: 'pointer', textAlign: 'left', padding: 0, transition: 'color 0.2s ease' }}
                        onMouseEnter={e => e.target.style.color = 'var(--ink-50)'}
                        onMouseLeave={e => e.target.style.color = 'var(--ink-30)'}
                      >
                        No account? Request access →
                      </button>
                    </>
                  )}
                  {mode === 'signup' && (
                    <button type="button" onClick={() => { setMode('signin'); setError('') }}
                      style={{ background: 'none', border: 'none', color: 'var(--ink-30)', fontFamily: 'var(--mono)', fontSize: '1.1rem', letterSpacing: '0.05em', cursor: 'pointer', textAlign: 'left', padding: 0, transition: 'color 0.2s ease' }}
                      onMouseEnter={e => e.target.style.color = 'var(--ink-50)'}
                      onMouseLeave={e => e.target.style.color = 'var(--ink-30)'}
                    >
                      Already have access? Sign in →
                    </button>
                  )}
                  {mode === 'forgot' && (
                    <button type="button" onClick={() => { setMode('signin'); setError(''); setSuccess(false) }}
                      style={{ background: 'none', border: 'none', color: 'var(--ink-30)', fontFamily: 'var(--mono)', fontSize: '1.1rem', letterSpacing: '0.05em', cursor: 'pointer', textAlign: 'left', padding: 0, transition: 'color 0.2s ease' }}
                      onMouseEnter={e => e.target.style.color = 'var(--ink-50)'}
                      onMouseLeave={e => e.target.style.color = 'var(--ink-30)'}
                    >
                      ← Back to sign in
                    </button>
                  )}
                </div>
              </motion.form>
            )}

            {/* Disclaimer */}
            <motion.p
              initial={{ opacity: 1 }}
              animate={{ opacity: 1 }}
              transition={{ duration: 0.6, delay: 0.8 }}
              style={{ marginTop: '5.6rem', fontFamily: 'var(--mono)', fontSize: '0.9rem', color: 'var(--ink-30)', letterSpacing: '0.04em', lineHeight: 1.6 }}
            >
              OVRE is in private beta. Access is by invitation only.
              Not investment advice.
            </motion.p>
          </motion.div>
        </AnimatePresence>
      </div>

      <style>{`
        @keyframes spin {
          to { transform: rotate(360deg); }
        }
      `}</style>
    </div>
  )
}

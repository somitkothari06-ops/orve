import { useState, useEffect } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { GoogleLogin } from '@react-oauth/google'
import { useAuth } from '../hooks/useAuth.js'
import CustomCursor from '../components/CustomCursor.jsx'
import {
  MeshGradient, DotPattern, FilmGrain, TextScramble,
  MagneticButton,
} from '../components/Primitives.jsx'

export default function Login() {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const redirect = searchParams.get('redirect') || '/app'
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [emailTouched, setEmailTouched] = useState(false)
  const [showForgot, setShowForgot] = useState(false)
  const { loading, error, clearError, loginWithGoogle, loginWithEmail } = useAuth()
  const emailValid = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)
  const passwordValid = password.length >= 8

  useEffect(() => { document.title = 'Sign in — ORVE' }, [])
  useEffect(() => { if (error) clearError() }, [email, password])

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!emailValid || !passwordValid) return
    await loginWithEmail(email, password, redirect)
  }

  return (
    <div className="page">
      <CustomCursor />

      {/* Fixed background layers */}
      <div className="fixed inset-0 w-full h-full" style={{ zIndex: 0, overflow: 'hidden' }}>
        <MeshGradient
          colors={['#000000', '#050510', '#0a0a20', '#000000', '#050510']}
          speed={0.0002}
          scale={0.0015}
          className="absolute inset-0 w-full h-full"
        />
        <FilmGrain intensity={0.02} fps={8} blendMode="overlay" />
        <DotPattern dotRadius={1} spacing={36} color="rgba(255,255,255,0.08)" className="absolute inset-0" />
      </div>

      <div style={{ position: 'relative', zIndex: 1 }}>
        <nav className="nav-right">
          <a
            href="/"
            onClick={(e) => { e.preventDefault(); navigate('/') }}
            data-cursor-hover
          >
            ORVE
          </a>
        </nav>

        <div className="login-inside">
          <div className="login-card">
            <TextScramble
              text="Sign in"
              trigger="mount"
              duration={600}
              className="login-title"
              as="div"
            />

            <p className="login-sub">
              Oracle Research &amp; Valuation Engine
            </p>

            {error && <div className="auth-error">{error}</div>}

            <form onSubmit={handleSubmit} className="login-form">
              <div className="login-field">
                <label htmlFor="email">Email</label>
                <input
                  id="email"
                  type="email"
                  className={emailTouched && !emailValid ? 'error' : ''}
                  placeholder="you@example.com"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  onBlur={() => setEmailTouched(true)}
                  required
                  autoComplete="email"
                  disabled={loading}
                />
                {emailTouched && !emailValid && (
                  <div className="login-hint">Enter a valid email</div>
                )}
              </div>

              <div className="login-field">
                <label htmlFor="password">Password</label>
                <input
                  id="password"
                  type="password"
                  className={password && !passwordValid ? 'error' : ''}
                  placeholder="Min 8 characters"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  minLength={8}
                  autoComplete="current-password"
                  disabled={loading}
                />
                {password && !passwordValid && (
                  <div className="login-hint">Minimum 8 characters</div>
                )}
              </div>

              <MagneticButton
                type="submit"
                disabled={loading || !emailValid || !passwordValid}
                className="login-submit-btn"
              >
                {loading ? 'Signing in\u2026' : 'Sign in'}
              </MagneticButton>
            </form>

            <div className="divider">or</div>

            <div className="google-wrap">
              <GoogleLogin
                onSuccess={async (credentialResponse) => {
                  await loginWithGoogle(credentialResponse.credential, redirect)
                }}
                onError={() => {}}
                theme="filled_black"
                size="large"
                shape="rectangular"
                text="signin_with"
                width="320"
              />
            </div>

            <div style={{ textAlign: 'center' }}>
              <button className="forgot-btn" onClick={() => setShowForgot(!showForgot)} data-cursor-hover>
                Forgot password?
              </button>
              {showForgot && (
                <div className="forgot-msg">
                  Contact your administrator to reset your password.
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

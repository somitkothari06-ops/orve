import { Link, useLocation } from 'react-router-dom'
import { motion } from 'motion/react'

export function Nav() {
  const loc = useLocation()
  const isSignIn = loc.pathname === '/signin'

  return (
    <motion.nav
      initial={{ opacity: 0, y: -10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.8, ease: [0.16, 1, 0.3, 1], delay: 0.3 }}
      style={{
        position: 'fixed',
        top: 0, left: 0, right: 0,
        zIndex: 100,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        padding: '1.6rem 1.6rem',
        pointerEvents: 'none',
      }}
    >
      <Link
        to="/"
        style={{
          pointerEvents: 'auto',
          textDecoration: 'none',
          fontFamily: "'Inter','SF Pro',system-ui,sans-serif",
          fontSize: '2rem',
          fontWeight: 800,
          letterSpacing: '0.08em',
          textTransform: 'uppercase',
          color: '#111',
        }}
      >
        OVRE
      </Link>

      <div style={{ display: 'flex', alignItems: 'center', gap: '0.8rem', pointerEvents: 'auto' }}>
        {!isSignIn && (
          <>
            <Link
              to="/signin?mode=signin"
              style={{
                textDecoration: 'none',
                fontFamily: "'Inter','SF Pro',system-ui,sans-serif",
                fontSize: '0.9rem',
                fontWeight: 600,
                letterSpacing: '0.06em',
                textTransform: 'uppercase',
                color: '#111',
                padding: '0.7rem 1.6rem',
                border: '2px solid #111',
                borderRadius: '3rem',
                whiteSpace: 'nowrap',
                transition: 'background 0.2s ease',
                background: '#fff',
              }}
              onMouseEnter={e => { e.currentTarget.style.background = '#f0f0f0' }}
              onMouseLeave={e => { e.currentTarget.style.background = '#fff' }}
            >
              Log In
            </Link>
            <Link
              to="/signin?mode=signup"
              style={{
                textDecoration: 'none',
                fontFamily: "'Inter','SF Pro',system-ui,sans-serif",
                fontSize: '0.9rem', fontWeight: 600,
                letterSpacing: '0.06em', textTransform: 'uppercase',
                color: '#fff', background: '#111',
                padding: '0.7rem 1.6rem', border: '2px solid #111',
                borderRadius: '3rem', whiteSpace: 'nowrap',
                cursor: 'pointer', transition: 'opacity 0.2s',
              }}
              onMouseEnter={e => e.currentTarget.style.opacity = '0.85'}
              onMouseLeave={e => e.currentTarget.style.opacity = '1'}
            >
              Sign Up
            </Link>
          </>
        )}
        {isSignIn && (
          <Link
            to="/"
            style={{
              textDecoration: 'none',
              fontFamily: 'var(--sans)',
              fontSize: '1.2rem',
              fontWeight: 500,
              letterSpacing: '0.08em',
              textTransform: 'uppercase',
              color: 'var(--ink-50)',
              transition: 'color 0.2s ease',
            }}
            onMouseEnter={e => e.target.style.color = 'var(--ink)'}
            onMouseLeave={e => e.target.style.color = 'var(--ink-50)'}
          >
            Back
          </Link>
        )}
      </div>
    </motion.nav>
  )
}

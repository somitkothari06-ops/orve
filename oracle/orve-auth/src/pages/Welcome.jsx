import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import CustomCursor from '../components/CustomCursor.jsx'
import TiltCard from '../components/TiltCard.jsx'
import ParallaxSection from '../components/ParallaxSection.jsx'
import NumberCounter from '../components/NumberCounter.jsx'
import {
  MeshGradient, DotPattern, FilmGrain,
  ScrollReveal, TextScramble,
  MagneticButton,
} from '../components/Primitives.jsx'

export default function Welcome() {
  const navigate = useNavigate()
  const [scrollPct, setScrollPct] = useState(0)

  useEffect(() => {
    const handleScroll = () => {
      const h = document.documentElement.scrollHeight - window.innerHeight
      setScrollPct(h > 0 ? Math.round((window.scrollY / h) * 100) : 0)
    }
    window.addEventListener('scroll', handleScroll, { passive: true })
    return () => window.removeEventListener('scroll', handleScroll)
  }, [])

  useEffect(() => { document.title = 'ORVE — Oracle Research & Valuation Engine' }, [])

  return (
    <div className="page">
      <CustomCursor />
      <div className="scroll-pct">{scrollPct}%</div>

      <nav className="nav-right">
        <a
          href="/login"
          onClick={(e) => { e.preventDefault(); navigate('/login') }}
          data-cursor-hover
        >
          Sign in
        </a>
      </nav>

      {/* ─── HERO ────────────────────────────────────────────────────── */}
      <section className="hero">
        <MeshGradient />
        <DotPattern />
        <FilmGrain />

        <motion.div
          className="hero-content"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 0.8, ease: [0.16, 1, 0.3, 1], delay: 0.5 }}
        >
          <div style={{ marginBottom: '1.6rem' }}>
            <TextScramble
              text="Oracle Research &amp; Valuation Engine"
              trigger="mount"
              duration={600}
              className="hero-label"
              as="div"
            />
          </div>

          <p className="hero-line">
            A personal Indian equity research terminal — valuation math, Sovrenn quality screening, live macro context &amp; institutional-grade narrative generation
          </p>

          <div className="flex gap-8 items-center" style={{ marginTop: '2.4rem', marginBottom: '4.8rem' }}>
            <MagneticButton onClick={() => navigate('/login')}>
              Sign in to ORVE
            </MagneticButton>
            <button
              className="cta-link-text"
              onClick={() => {
                localStorage.setItem('orve_token', 'guest')
                window.location.href = '/app?guest=true'
              }}
              data-cursor-hover
            >
              View demo
            </button>
          </div>

          <div className="flex gap-8" style={{ gap: '4.8rem' }}>
            <NumberCounter value={5} suffix="" label="Valuation methods" duration={1.5} />
            <NumberCounter value={7} suffix="" label="Quality gates" duration={1.5} />
            <NumberCounter value={3} suffix="" label="Data sources" duration={1.5} />
          </div>
        </motion.div>

        <motion.div
          className="hero-scroll"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 1.5, duration: 0.5 }}
        >
          Scroll down
        </motion.div>
      </section>

      {/* ─── FEATURES ────────────────────────────────────────────────── */}
      <div style={{ position: 'relative', zIndex: 1 }}>
        <ParallaxSection speed={0.3} className="features-wrap">
          <ScrollReveal variant="fade-up">
            <div className="features-label">Capabilities</div>
          </ScrollReveal>

          <div className="features-grid">
            {[
              {
                title: 'Methods',
                items: ['DCF', 'Peer P/E', 'EV/EBITDA', 'Reverse DCF', 'P/B × RoE'],
              },
              {
                title: 'Features',
                items: ['VEDA universe screening', 'Live macro context', 'AI narrative generation', 'Sovrenn quality gates', 'Portfolio P&L tracking', 'Volatility cone & technicals'],
              },
              {
                title: 'Data Sources',
                items: ['NSE India', 'BSE', 'Yahoo Finance', 'RBI', 'FRED'],
              },
            ].map((group) => (
              <TiltCard key={group.title} maxTilt={6} glareColor="rgba(255,255,255,0.06)">
                <div className="box-title">{group.title}</div>
                <ul className="box-list">
                  {group.items.map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
              </TiltCard>
            ))}
          </div>
        </ParallaxSection>

        <ParallaxSection speed={-0.2} className="cta-wrap">
          <ScrollReveal variant="blur-in">
            <div className="cta-line-left">Not the finish line.</div>
          </ScrollReveal>
          <ScrollReveal variant="fade-up" delay={0.1}>
            <h2 className="cta-headline">
              Let's build your<br />research terminal.
            </h2>
          </ScrollReveal>
          <div className="cta-links">
            <ScrollReveal variant="fade-up" delay={0.15}>
              <MagneticButton onClick={() => navigate('/login')}>
                Sign in to ORVE
              </MagneticButton>
            </ScrollReveal>
            <ScrollReveal variant="fade-up" delay={0.25}>
              <button
                className="cta-link-text"
                onClick={() => {
                  localStorage.setItem('orve_token', 'guest')
                  window.location.href = '/app?guest=true'
                }}
                data-cursor-hover
              >
                View demo
              </button>
            </ScrollReveal>
          </div>
        </ParallaxSection>

        <footer className="footer-note">
          <ScrollReveal variant="fade-up" delay={0.1}>
            <p>ORVE is a personal research tool. Nothing here is financial advice. All valuations are illustrative models, not recommendations.</p>
          </ScrollReveal>
          <ScrollReveal variant="fade-up" delay={0.2}>
            <div className="copy">ORVE 2026</div>
          </ScrollReveal>
        </footer>
      </div>
    </div>
  )
}

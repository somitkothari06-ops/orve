import { useRef, useEffect, useState } from 'react'
import { motion, AnimatePresence } from 'motion/react'
import { Link } from 'react-router-dom'
import { getScrollState } from '../three/PathSystem'

const ease = [0.16, 1, 0.3, 1]

const GLASS = {
  bg: '#ffffff',
  border: '2px solid #111111',
  borderRadius: '20px',
  padding: '2.2rem 2.6rem',
  accent: '#111111',
  subColor: 'rgba(0,0,0,0.50)',
  tagStyle: {
    background: '#ffffff',
    border: '2px solid #111111',
    color: '#111111',
  },
}

const BOARD_STYLES = {
  opening: {
    accent: '#f5c842',
    textColor: '#ffffff',
    isRaw: true,
  },
  1: { ...GLASS, label: '01' },
  2: { ...GLASS, label: '02' },
  3: { ...GLASS, label: '03' },
  4: { ...GLASS, label: '04' },
  5: { ...GLASS, label: '05' },
}

const CHAPTERS = {
  opening: {
    headline: 'Know what a\nbusiness is worth.',
    showCta: false,
  },
  1: {
    label: 'Valuation Integration',
    headline: 'One stock. Five methods.',
    body: 'Every valuation method has blind spots. OVRE runs DCF, EV/EBITDA, Peer-PE, SoTP, and P/B×RoE in parallel — then lets them argue until the best answer wins. No single method gets the final say.',
    badges: ['DCF', 'EV/EBITDA', 'Peer-PE', 'SoTP', 'P/B×RoE'],
    showCta: false,
  },
  2: {
    label: 'Dynamic Dossier',
    headline: 'No black boxes.',
    body: 'Every input that drives the valuation is visible and editable. Toggle any assumption and watch Bear, Base, and Bull scenarios reshape in real time. If you can\'t change it, you can\'t trust it.',
    stats: [
      { v: '100%', l: 'Assumptions editable' },
      { v: '3', l: 'Scenarios mapped' },
      { v: '0', l: 'Hidden inputs' },
    ],
    showCta: false,
  },
  3: {
    label: 'Portfolio Scaling',
    headline: 'Scale without dilution.',
    body: 'The same engine that values one stock runs across your entire universe. Rank by margin of safety. Track catalysts. Know which bets are genuinely undervalued — and which ones just feel cheap.',
    stats: [
      { v: '∞', l: 'Universe size' },
      { v: 'Live', l: 'Catalyst feed' },
      { v: 'MoS', l: 'Primary rank' },
    ],
    showCta: false,
  },
  4: {
    label: 'Data Provenance',
    headline: 'Source or it didn\'t happen.',
    body: 'Management forward claims are tagged CLAIM — directional signals, not hard numbers. Provenance badges trace every input. When the engine sees overvaluation, it flags it and tells you to wait.',
    badges: ['CLAIM', 'Provenance', 'Overvalued Alert'],
    showCta: false,
  },
  5: {
    label: 'Conflict-Free Research',
    headline: 'Own your research.',
    body: 'No banking ties. No structural buy-bias. No hallucinated targets. Just deterministic, sourced, transparent equity research — built for the investor, not the sell-side.',
    showCta: true,
  },
}

// ─── Glass panel frame ────────────────────────────────────────────────────────
function BoardFrame({ children, chapterKey }) {
  const style = BOARD_STYLES[chapterKey]
  if (!style) return null
  if (style.isRaw) return children

  return (
    <div style={{
      background: style.bg,
      border: style.border || 'none',
      borderRadius: style.borderRadius || '0',
      padding: style.padding || '0',
      boxShadow: '4px 4px 0 #111111',
    }}>
      {children}
    </div>
  )
}

// ─── Chapter number badge ─────────────────────────────────────────────────────
function ChapterLabel({ label }) {
  if (!label) return null
  return (
    <div style={{
      fontFamily: "'Inter', 'SF Pro', system-ui, sans-serif",
      fontSize: '0.75rem',
      fontWeight: 600,
      letterSpacing: '0.12em',
      textTransform: 'uppercase',
      color: 'rgba(0,0,0,0.30)',
      marginBottom: '0.6rem',
    }}>
      {label}
    </div>
  )
}

// ─── Content per chapter ─────────────────────────────────────────────────────
function BoardContent({ chapterKey, data, style }) {
  if (!data || !style) return null
  const isOpen = chapterKey === 'opening'

  return (
    <motion.div
      key={chapterKey}
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -8 }}
      transition={{ duration: 0.4, ease }}
    >
      {!isOpen && <ChapterLabel label={data.label} />}

      <h2 style={{
        marginBottom: isOpen ? '0' : '0.8rem',
        whiteSpace: 'pre-line',
        fontSize: isOpen ? 'clamp(2.6rem, 3.2vw, 4.8rem)' : 'clamp(1.6rem, 2vw, 2.4rem)',
        lineHeight: 1.15,
        fontWeight: 700,
        fontFamily: "'Inter', 'SF Pro', system-ui, sans-serif",
        color: isOpen ? '#ffffff' : '#111111',
        letterSpacing: '-0.02em',
        textShadow: isOpen ? '0 2px 8px rgba(0,0,0,0.6)' : 'none',
      }}>
        {data.headline}
      </h2>

      {!isOpen && (
        <>
          <p style={{
            maxWidth: '34rem',
            marginBottom: '1.8rem',
            fontSize: 'clamp(1rem, 1.1vw, 1.2rem)',
            lineHeight: 1.6,
            fontFamily: "'Inter', 'SF Pro', system-ui, sans-serif",
            fontWeight: 400,
            color: style.subColor,
          }}>
            {data.body}
          </p>

          {/* Method badges */}
          {data.badges && (
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '0.4rem' }}>
              {data.badges.map((b, i) => (
                <motion.span
                  key={b}
                  initial={{ opacity: 0, scale: 0.85 }}
                  animate={{ opacity: 1, scale: 1 }}
                  transition={{ delay: 0.2 + i * 0.06, ease }}
                  style={{
                    display: 'inline-flex',
                    padding: '0.35rem 0.9rem',
                    borderRadius: '4px',
                    fontFamily: "'Inter', 'SF Pro', system-ui, sans-serif",
                    fontSize: '0.72rem',
                    fontWeight: 600,
                    letterSpacing: '0.06em',
                    textTransform: 'uppercase',
                    ...style.tagStyle,
                  }}
                >
                  {b}
                </motion.span>
              ))}
            </div>
          )}

          {/* Stat counters */}
          {data.stats && (
            <div style={{ display: 'flex', gap: '2.4rem', marginBottom: '0.4rem' }}>
              {data.stats.map((s, i) => (
                <motion.div
                  key={s.l}
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: 0.22 + i * 0.07, ease }}
                >
                  <div style={{
                    fontFamily: "'Inter', 'SF Pro', system-ui, sans-serif",
                    fontSize: 'clamp(1.6rem, 2.2vw, 2.6rem)',
                    fontWeight: 700,
                    color: '#111111',
                    letterSpacing: '-0.02em',
                    lineHeight: 1,
                  }}>
                    {s.v}
                  </div>
                  <div style={{
                    fontFamily: "'Inter', 'SF Pro', system-ui, sans-serif",
                    fontSize: '0.68rem',
                    fontWeight: 500,
                    color: 'rgba(0,0,0,0.35)',
                    textTransform: 'uppercase',
                    letterSpacing: '0.08em',
                    marginTop: '0.25rem',
                  }}>
                    {s.l}
                  </div>
                </motion.div>
              ))}
            </div>
          )}
        </>
      )}

      {/* CTA buttons */}
      {data.showCta && (
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.35, ease }}
          style={{ marginTop: '2.4rem', display: 'flex', gap: '1rem', flexWrap: 'wrap' }}
        >
          <Link
            to="/signin"
            style={{
              display: 'inline-flex', alignItems: 'center', gap: '0.6rem',
              padding: '0.9rem 2.4rem',
              background: '#111111', color: '#ffffff',
              fontFamily: "'Inter', 'SF Pro', system-ui, sans-serif",
              fontSize: '0.9rem', fontWeight: 600,
              letterSpacing: '0.05em', textTransform: 'uppercase',
              borderRadius: '3rem', border: '2px solid #111111',
              textDecoration: 'none', cursor: 'pointer',
              transition: 'opacity 0.2s ease',
            }}
            onMouseEnter={e => e.currentTarget.style.opacity = '0.85'}
            onMouseLeave={e => e.currentTarget.style.opacity = '1'}
          >
            Start Tracking
          </Link>
          <Link
            to="/signin?mode=signin"
            style={{
              display: 'inline-flex', alignItems: 'center',
              padding: '0.9rem 2.4rem',
              background: '#ffffff', color: '#111111',
              fontFamily: "'Inter', 'SF Pro', system-ui, sans-serif",
              fontSize: '0.9rem', fontWeight: 600,
              letterSpacing: '0.05em', textTransform: 'uppercase',
              borderRadius: '3rem', border: '2px solid #111111',
              textDecoration: 'none', cursor: 'pointer',
              transition: 'opacity 0.2s ease',
            }}
            onMouseEnter={e => e.currentTarget.style.opacity = '0.75'}
            onMouseLeave={e => e.currentTarget.style.opacity = '1'}
          >
            Sign In
          </Link>
        </motion.div>
      )}
    </motion.div>
  )
}

// ─── Scroll cues ─────────────────────────────────────────────────────────────
function ScrollCue({ phase }) {
  const isOpen = phase === 'opening'
  const isRoll = phase === 'rolling'
  return (
    <AnimatePresence>
      {(isOpen || isRoll) && (
        <motion.div
          key={phase}
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.5 }}
          style={{
            position: 'fixed',
            bottom: '3.2rem',
            left: '50%',
            transform: 'translateX(-50%)',
            zIndex: 15,
            pointerEvents: 'none',
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            gap: '0.5rem',
          }}
        >
          <motion.div
            animate={{ y: [0, 6, 0] }}
            transition={{ repeat: Infinity, duration: 1.8, ease: 'easeInOut' }}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.8rem',
              padding: '0.9rem 2rem',
              borderRadius: '3rem',
              background: 'rgba(255,255,255,0.18)',
              backdropFilter: 'blur(8px)',
              border: '1.5px solid rgba(255,255,255,0.55)',
              boxShadow: '0 4px 24px rgba(0,0,0,0.25)',
              fontFamily: "'JetBrains Mono', 'Consolas', monospace",
              fontSize: '1.05rem',
              letterSpacing: '0.14em',
              textTransform: 'uppercase',
              color: '#fff',
              fontWeight: 600,
              textShadow: '0 1px 6px rgba(0,0,0,0.4)',
              cursor: 'default',
              userSelect: 'none',
            }}
          >
            <span style={{ fontSize: '1.1rem' }}>↓</span>
            {isOpen ? 'Scroll to launch the coin' : 'Keep scrolling'}
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}

// ─── Main overlay ─────────────────────────────────────────────────────────────
export function ChapterOverlay({ scrollProgress }) {
  const [phase, setPhase] = useState('opening')
  const [chapter, setChapter] = useState(null)
  const rafRef = useRef(null)

  useEffect(() => {
    function tick() {
      const state = getScrollState(scrollProgress.current)
      setPhase(state.phase)
      setChapter(state.chapter || null)
      rafRef.current = requestAnimationFrame(tick)
    }
    rafRef.current = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(rafRef.current)
  }, [scrollProgress])

  const showBoard  = phase === 'stop' || phase === 'fountain'
  const chapterKey = showBoard ? chapter : (phase === 'opening' ? 'opening' : null)
  const data       = chapterKey ? CHAPTERS[chapterKey] : null
  const style      = chapterKey ? BOARD_STYLES[chapterKey] : null

  return (
    <>
      {/* Chapter panel — top-left glass card */}
      <div
        style={{
          position: 'fixed',
          top: '10rem',
          left: '3.2rem',
          zIndex: 15,
          maxWidth: '38rem',
          pointerEvents: showBoard ? 'auto' : 'none',
        }}
      >
        <AnimatePresence mode="wait">
          {chapterKey && data && (
            <motion.div
              key={chapterKey}
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              transition={{ duration: 0.4, ease }}
            >
              <BoardFrame chapterKey={chapterKey}>
                <BoardContent chapterKey={chapterKey} data={data} style={style} />
              </BoardFrame>
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      <ScrollCue phase={phase} />
    </>
  )
}

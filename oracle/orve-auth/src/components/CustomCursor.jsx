import { useEffect, useState, useRef } from 'react'
import { motion, useMotionValue, useSpring } from 'framer-motion'

const isTouchDevice = () => matchMedia('(pointer: coarse)').matches
const prefersReducedMotion = () => matchMedia('(prefers-reduced-motion: reduce)').matches

const hoverable = (el) => {
  if (!el || el === document.body || el === document.documentElement) return false
  if (el.hasAttribute('data-cursor-hover')) return true
  if (el.tagName === 'A' || el.tagName === 'BUTTON') return true
  return hoverable(el.parentElement)
}

export default function CustomCursor() {
  const [visible, setVisible] = useState(false)
  const [hover, setHover] = useState(false)

  const cursorX = useMotionValue(-100)
  const cursorY = useMotionValue(-100)
  const ringX = useMotionValue(-100)
  const ringY = useMotionValue(-100)

  const springDot = useSpring(cursorX, { stiffness: 500, damping: 28 })
  const springDotY = useSpring(cursorY, { stiffness: 500, damping: 28 })
  const springRing = useSpring(ringX, { stiffness: 200, damping: 20 })
  const springRingY = useSpring(ringY, { stiffness: 200, damping: 20 })

  const prevRef = useRef({ x: 0, y: 0 })

  useEffect(() => {
    if (isTouchDevice() || prefersReducedMotion()) return

    const onMouseMove = (e) => {
      cursorX.set(e.clientX)
      cursorY.set(e.clientY)
      prevRef.current = { x: e.clientX, y: e.clientY }
      if (!visible) setVisible(true)
    }

    const onMouseOver = (e) => {
      setHover(hoverable(e.target))
    }

    const onMouseOut = () => setHover(false)

    const raf = () => {
      const { x, y } = prevRef.current
      ringX.set(x)
      ringY.set(y)
    }

    let rafId
    const loop = () => {
      raf()
      rafId = requestAnimationFrame(loop)
    }
    rafId = requestAnimationFrame(loop)

    window.addEventListener('mousemove', onMouseMove)
    document.addEventListener('mouseover', onMouseOver)
    document.addEventListener('mouseout', onMouseOut)

    return () => {
      cancelAnimationFrame(rafId)
      window.removeEventListener('mousemove', onMouseMove)
      document.removeEventListener('mouseover', onMouseOver)
      document.removeEventListener('mouseout', onMouseOut)
    }
  }, [visible, cursorX, cursorY, ringX, ringY])

  return (
    <>
      <style>{`
        .custom-cursor-dot,
        .custom-cursor-ring {
          position: fixed;
          top: 0; left: 0;
          pointer-events: none;
          z-index: 9999;
          mix-blend-mode: difference;
          border-radius: 50%;
        }
        .custom-cursor-dot {
          width: 6px; height: 6px;
          background: #fff;
          transform: translate(-50%, -50%);
        }
        .custom-cursor-dot.hover {
          transform: translate(-50%, -50%) scale(2);
          opacity: 0.5;
        }
        .custom-cursor-ring {
          width: 20px; height: 20px;
          border: 1px solid rgba(255,255,255,0.8);
          transform: translate(-50%, -50%);
        }
        .custom-cursor-ring.hover {
          transform: translate(-50%, -50%) scale(3);
          border-color: rgba(255,255,255,0.4);
        }
      `}</style>
      <motion.div
        className={`custom-cursor-dot${hover ? ' hover' : ''}`}
        style={{ x: springDot, y: springDotY, opacity: visible ? 1 : 0 }}
      />
      <motion.div
        className={`custom-cursor-ring${hover ? ' hover' : ''}`}
        style={{ x: springRing, y: springRingY, opacity: visible ? 1 : 0 }}
      />
    </>
  )
}

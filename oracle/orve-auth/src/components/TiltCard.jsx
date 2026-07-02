import { useRef } from 'react'
import { motion, useMotionValue, useSpring, useTransform, useMotionTemplate } from 'framer-motion'
import cn from '../lib/utils.js'

export default function TiltCard({ children, className, maxTilt = 8, glareColor = 'rgba(255,255,255,0.06)', scale = 1.02 }) {
  const ref = useRef(null)
  const x = useMotionValue(0.5)
  const y = useMotionValue(0.5)

  const rotateX = useTransform(y, [0, 1], [maxTilt, -maxTilt])
  const rotateY = useTransform(x, [0, 1], [-maxTilt, maxTilt])

  const springRotateX = useSpring(rotateX, { stiffness: 300, damping: 30 })
  const springRotateY = useSpring(rotateY, { stiffness: 300, damping: 30 })

  const glareX = useTransform(x, [0, 1], [0, 100])
  const glareY = useTransform(y, [0, 1], [0, 100])

  const glareBackground = useMotionTemplate`radial-gradient(circle at ${glareX}% ${glareY}%, ${glareColor}, transparent 60%)`

  function handleMouseMove(e) {
    if (!ref.current) return
    const rect = ref.current.getBoundingClientRect()
    x.set((e.clientX - rect.left) / rect.width)
    y.set((e.clientY - rect.top) / rect.height)
  }

  function handleMouseLeave() {
    x.set(0.5)
    y.set(0.5)
  }

  return (
    <motion.div
      ref={ref}
      onMouseMove={handleMouseMove}
      onMouseLeave={handleMouseLeave}
      style={{
        rotateX: springRotateX,
        rotateY: springRotateY,
        transformPerspective: 1000,
      }}
      whileHover={{ scale }}
      className={cn('tilt-card', className)}
    >
      <motion.div className="tilt-glare" style={{ background: glareBackground }} />
      <div className="relative z-10">{children}</div>
      <style>{`
        .tilt-card {
          position: relative;
          overflow: hidden;
          background: rgba(255,255,255,0.02);
          border: 1px solid rgba(255,255,255,0.06);
          will-change: transform;
        }
        .tilt-glare {
          pointer-events: none;
          position: absolute;
          inset: -1px;
          opacity: 0;
          transition: opacity 0.3s ease;
        }
        .tilt-card:hover .tilt-glare { opacity: 1; }
      `}</style>
    </motion.div>
  )
}

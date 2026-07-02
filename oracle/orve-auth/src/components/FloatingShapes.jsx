import { useEffect } from 'react'
import { motion, useMotionValue, useSpring, useTransform, useMotionTemplate } from 'framer-motion'

const SHAPES = [
  { type: 'circle', size: 60, x: '10%', y: '20%', d: 18, delay: 0, o: 0.04 },
  { type: 'ring', size: 80, x: '70%', y: '60%', d: 24, delay: 2, o: 0.05 },
  { type: 'dot', size: 6, x: '30%', y: '70%', d: 20, delay: 1, o: 0.08 },
  { type: 'line', size: 40, x: '85%', y: '30%', d: 22, delay: 3, o: 0.06, h: true },
  { type: 'circle', size: 30, x: '50%', y: '80%', d: 16, delay: 0.5, o: 0.05 },
  { type: 'ring', size: 50, x: '20%', y: '50%', d: 26, delay: 4, o: 0.03 },
  { type: 'dot', size: 4, x: '60%', y: '15%', d: 28, delay: 0.2, o: 0.07 },
  { type: 'line', size: 60, x: '40%', y: '40%', d: 19, delay: 1.5, o: 0.05, v: true },
  { type: 'ring', size: 40, x: '90%', y: '80%', d: 17, delay: 3.5, o: 0.04 },
  { type: 'circle', size: 15, x: '75%', y: '10%', d: 30, delay: 0.8, o: 0.06 },
  { type: 'dot', size: 5, x: '15%', y: '90%', d: 21, delay: 2.5, o: 0.07 },
  { type: 'ring', size: 70, x: '55%', y: '45%', d: 25, delay: 1.2, o: 0.03 },
]

export default function FloatingShapes() {
  const mouseX = useMotionValue(0.5)
  const mouseY = useMotionValue(0.5)

  useEffect(() => {
    const handleMove = (e) => {
      mouseX.set(e.clientX / window.innerWidth)
      mouseY.set(e.clientY / window.innerHeight)
    }
    window.addEventListener('mousemove', handleMove)
    return () => window.removeEventListener('mousemove', handleMove)
  }, [mouseX, mouseY])

  const mx = useSpring(mouseX, { stiffness: 40, damping: 25 })
  const my = useSpring(mouseY, { stiffness: 40, damping: 25 })
  const tx = useTransform(mx, [0, 1], [-10, 10])
  const ty = useTransform(my, [0, 1], [-10, 10])
  const parallax = useMotionTemplate`translate(${tx}px, ${ty}px)`

  return (
    <motion.div className='fixed inset-0 pointer-events-none' style={{ zIndex: 1, transform: parallax }}>
      {SHAPES.map((s, i) => {
        const isRing = s.type === 'ring'
        const isLine = s.h || s.v
        const w = s.h ? s.size : isLine ? 1 : s.size
        const h = s.v ? s.size : isLine ? 1 : s.size

        return (
          <motion.div
            key={i}
            className='absolute'
            style={{
              left: s.x,
              top: s.y,
              width: w,
              height: h,
              marginLeft: -(w / 2),
              marginTop: -(h / 2),
              borderRadius: isLine ? 0 : '50%',
              background: isRing ? 'none' : `rgba(255,255,255,${s.o})`,
              border: isRing ? `1px solid rgba(255,255,255,${s.o})` : 'none',
            }}
            animate={{
              y: [0, -(18 + (i % 3) * 4), 0, 18 + (i % 3) * 4, 0],
              x: i % 2 === 0 ? [0, 12, 0, -12, 0] : [0, -12, 0, 12, 0],
              rotate: isLine ? [0, 90, 180, 270, 360] : [0, 360],
              scale: [1, 1.06, 1, 0.94, 1],
              opacity: [s.o, s.o * 1.4, s.o, s.o * 0.6, s.o],
            }}
            transition={{
              duration: s.d,
              repeat: Infinity,
              delay: s.delay,
              ease: 'easeInOut',
              rotate: { duration: s.d * 2, ease: 'linear', repeat: Infinity },
            }}
          />
        )
      })}
    </motion.div>
  )
}

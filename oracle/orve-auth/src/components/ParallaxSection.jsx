import { useRef } from 'react'
import { motion, useScroll, useTransform, useSpring } from 'framer-motion'
import cn from '../lib/utils.js'

export default function ParallaxSection({ children, speed = 0.5, className, as: Tag = 'section' }) {
  const ref = useRef(null)
  const { scrollYProgress } = useScroll({
    target: ref,
    offset: ['start end', 'end start']
  })

  const y = useTransform(scrollYProgress, [0, 1], [speed * 100, speed * -100])
  const springY = useSpring(y, { stiffness: 100, damping: 30 })

  return (
    <Tag ref={ref} className={cn('relative overflow-hidden', className)}>
      <motion.div className="parallax-content" style={{ y: springY }}>
        {children}
      </motion.div>
      <style>{`
        .parallax-content { will-change: transform; }
      `}</style>
    </Tag>
  )
}

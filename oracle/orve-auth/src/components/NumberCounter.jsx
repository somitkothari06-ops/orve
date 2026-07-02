import { useEffect, useRef } from 'react'
import { motion, useInView, useMotionValue, useSpring, useTransform } from 'framer-motion'
import cn from '../lib/utils.js'

export default function NumberCounter({ value, duration = 2, prefix = '', suffix = '', decimals = 0, className, label }) {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, margin: '-100px' })
  const count = useMotionValue(0)
  const spring = useSpring(count, { stiffness: 100 / duration, damping: 20 / duration })
  const display = useTransform(spring, (v) => `${prefix}${v.toFixed(decimals)}${suffix}`)

  useEffect(() => {
    if (isInView) {
      count.set(value)
    }
  }, [isInView, value, count])

  return (
    <div ref={ref} className={cn('counter', className)}>
      <motion.span className="counter-value">{display}</motion.span>
      {label && <div className="counter-label">{label}</div>}
      <style>{`
        .counter { text-align: center; }
        .counter-value {
          font-size: 4.8rem;
          font-weight: 700;
          color: var(--ink);
          letter-spacing: -0.03em;
          line-height: 1;
        }
        .counter-label {
          font-size: 1.2rem;
          font-weight: 500;
          color: var(--ink-30);
          letter-spacing: 0.1em;
          text-transform: uppercase;
          margin-top: 0.8rem;
        }
      `}</style>
    </div>
  )
}

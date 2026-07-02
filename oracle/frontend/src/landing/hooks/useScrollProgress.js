import { useRef, useEffect } from 'react'

// Chapter stop ranges from PathSystem getScrollState
const STOPS = [
  { start: 0.34, end: 0.42 },
  { start: 0.50, end: 0.58 },
  { start: 0.64, end: 0.71 },
  { start: 0.77, end: 0.84 },
  { start: 0.90, end: 0.95 },
]
const PAUSE_MS = 2800

export function useScrollProgress() {
  const progress = useRef(0)
  const firstScroll = useRef(false)
  const autoRAF = useRef(null)
  const autoActive = useRef(false)
  const lastUserScroll = useRef(0)
  const stopEnterTime = useRef(0)
  const lastStop = useRef(-1)
  const stopAutoReached = useRef(false)
  const wasAutoInactive = useRef(false)
  const autoResumeTime = useRef(0)

  useEffect(() => {
    function isInStop(p) {
      for (let i = 0; i < STOPS.length; i++) {
        if (p >= STOPS[i].start && p < STOPS[i].end) return i
      }
      return -1
    }

    function onScroll() {
      const max = document.documentElement.scrollHeight - window.innerHeight
      progress.current = max > 0 ? Math.min(1, window.scrollY / max) : 0
      lastUserScroll.current = performance.now()
      stopAutoReached.current = false
      if (!autoRAF.current) {
        autoRAF.current = requestAnimationFrame(tick)
      }
      if (progress.current > 0.02 && !firstScroll.current) {
        firstScroll.current = true
      }
    }

    function tick() {
      if (!firstScroll.current) { autoRAF.current = requestAnimationFrame(tick); return }

      const now = performance.now()
      const p = progress.current

      if (now - lastUserScroll.current < 200) {
        autoActive.current = false
        wasAutoInactive.current = true
        autoRAF.current = requestAnimationFrame(tick)
        return
      }

      if (wasAutoInactive.current) {
        wasAutoInactive.current = false
        autoResumeTime.current = now
      }

      autoActive.current = true

      if (p >= 1) { progress.current = 1; autoRAF.current = null; return }

      const SKIP_AFTER_USER_MS = 500
      const stopIdx = isInStop(p)
      if (stopIdx >= 0) {
        if (stopIdx !== lastStop.current) {
          lastStop.current = stopIdx
          stopEnterTime.current = now
          stopAutoReached.current = true
        }
        if (stopAutoReached.current &&
            now - autoResumeTime.current > SKIP_AFTER_USER_MS &&
            now - stopEnterTime.current < PAUSE_MS) {
          autoRAF.current = requestAnimationFrame(tick)
          return
        }
      }

      const speed = 0.0012
      const next = Math.min(1, p + speed)
      progress.current = next
      autoRAF.current = requestAnimationFrame(tick)
    }

    window.addEventListener('scroll', onScroll, { passive: true })
    onScroll()
    autoRAF.current = requestAnimationFrame(tick)

    return () => {
      window.removeEventListener('scroll', onScroll)
      cancelAnimationFrame(autoRAF.current)
    }
  }, [])

  return { progress, lastUserScroll, autoActive }
}

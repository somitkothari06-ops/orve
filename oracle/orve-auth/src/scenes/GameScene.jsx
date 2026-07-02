import { useRef, useEffect, useState } from 'react'
import { Game } from '../game/Game.js'

export default function GameScene({ onBuildingChange, onInteract }) {
  const containerRef = useRef(null)
  const gameRef = useRef(null)
  const [status, setStatus] = useState('loading')

  useEffect(() => {
    const container = containerRef.current
    if (!container) return

    let cancelled = false

    async function start() {
      try {
        const game = new Game(container, { onActiveBuilding: onBuildingChange, onInteract })
        gameRef.current = game
        await game.init()
        if (!cancelled) setStatus('ready')
      } catch (err) {
        if (!cancelled) setStatus('error')
      }
    }

    start()

    return () => {
      cancelled = true
      if (gameRef.current) {
        gameRef.current.destroy()
        gameRef.current = null
      }
    }
  }, [onBuildingChange, onInteract])

  return (
    <>
      {status === 'error' && (
        <div style={{
          position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center',
          color: '#ffb4ab', fontFamily: 'monospace', fontSize: '1.4rem', textAlign: 'center', padding: '2rem',
          background: '#0a0a1a', zIndex: 1,
        }}>
          3D engine failed to load — try refreshing or use a WebGL-compatible browser
        </div>
      )}
      <div
        ref={containerRef}
        style={{
          position: 'absolute',
          inset: 0,
          width: '100%',
          height: '100%',
          overflow: 'hidden',
        }}
      />
    </>
  )
}

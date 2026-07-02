import { useRef, useMemo } from 'react'
import { useFrame } from '@react-three/fiber'
import * as THREE from 'three'

const BIRD_COUNT = 18

// V-wing silhouette: two swept triangles + tiny body
function makeBirdGeo() {
  const verts = new Float32Array([
    // Left wing: shoulder → wingtip → wrist
    0,    0,    0,    -1.45, 0.42, 0,    -0.55, 0.08, 0,
    // Right wing
    0,    0,    0,     1.45, 0.42, 0,     0.55, 0.08, 0,
    // Tiny body streak
    -0.10, 0, -0.12,   0.10, 0, -0.12,   0, 0.06, 0.08,
  ])
  const geo = new THREE.BufferGeometry()
  geo.setAttribute('position', new THREE.Float32BufferAttribute(verts, 3))
  return geo
}

const BIRD_MAT = new THREE.MeshBasicMaterial({ color: '#18202e', side: THREE.DoubleSide })

// 18 birds in 3 loose flocks at different altitudes / radii
const BIRDS = Array.from({ length: BIRD_COUNT }, (_, i) => ({
  orbitR:     16 + (i % 5) * 5.5,
  height:     26 + (i % 7) * 1.6,
  orbitSpeed: 0.09 + (i % 4) * 0.032,
  orbitOff:   (i / BIRD_COUNT) * Math.PI * 2,
  wingFreq:   2.6 + (i % 6) * 0.35,
  wingPhase:  i * 0.88,
  bobAmp:     0.7 + (i % 4) * 0.4,
  bobFreq:    0.28 + (i % 5) * 0.11,
  scale:      0.24 + (i % 3) * 0.11,
}))

export function BirdSystem() {
  const meshRef = useRef()
  const geo     = useMemo(() => makeBirdGeo(), [])
  const dummy   = useMemo(() => new THREE.Object3D(), [])

  useFrame(({ clock }) => {
    if (!meshRef.current) return
    const t = clock.elapsedTime

    BIRDS.forEach((b, i) => {
      const angle = t * b.orbitSpeed + b.orbitOff
      dummy.position.set(
        Math.cos(angle) * b.orbitR,
        b.height + Math.sin(t * b.bobFreq + b.wingPhase) * b.bobAmp,
        Math.sin(angle) * b.orbitR,
      )
      // Face direction of travel
      dummy.rotation.y = -angle + Math.PI / 2

      // Wing flap — y-scale oscillates to simulate beating wings
      const flapT = Math.abs(Math.sin(t * b.wingFreq + b.wingPhase))
      dummy.scale.set(b.scale, b.scale * (0.5 + flapT * 0.9), b.scale)

      dummy.updateMatrix()
      meshRef.current.setMatrixAt(i, dummy.matrix)
    })
    meshRef.current.instanceMatrix.needsUpdate = true
  })

  return (
    <instancedMesh
      ref={meshRef}
      args={[geo, BIRD_MAT, BIRD_COUNT]}
      frustumCulled={false}
    />
  )
}

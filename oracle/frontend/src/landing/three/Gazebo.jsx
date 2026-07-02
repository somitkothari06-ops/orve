import * as THREE from 'three'

const WOOD = new THREE.MeshStandardMaterial({ color: '#7a5230', roughness: 0.88 })
const WOOD_DARK = new THREE.MeshStandardMaterial({ color: '#5a3a1e', roughness: 0.9 })
const ROOF = new THREE.MeshStandardMaterial({ color: '#4a3038', roughness: 0.85 })
const FLOOR = new THREE.MeshStandardMaterial({ color: '#8a6a42', roughness: 0.9 })

export function Gazebo({ position = [0, 0, 0], ry = 0 }) {
  return (
    <group position={position} rotation={[0, ry, 0]}>
      {/* Floor platform */}
      <mesh position={[0, 0.08, 0]} material={FLOOR} receiveShadow>
        <boxGeometry args={[3.6, 0.08, 3.6]} />
      </mesh>

      {/* 4 corner posts */}
      {[[-1.6, 0, -1.6], [1.6, 0, -1.6], [-1.6, 0, 1.6], [1.6, 0, 1.6]].map((p, i) => (
        <mesh key={i} position={[p[0], 1.6, p[2]]} material={WOOD} castShadow>
          <cylinderGeometry args={[0.08, 0.10, 3.2, 8]} />
        </mesh>
      ))}

      {/* Roof beams — cross beams on top of posts */}
      {[[-1.6, 3.2, 0], [1.6, 3.2, 0], [0, 3.2, -1.6], [0, 3.2, 1.6]].map((p, i) => (
        <mesh key={`rb${i}`} position={p} material={WOOD_DARK} castShadow>
          <boxGeometry args={i < 2 ? [0.10, 0.10, 3.4] : [3.4, 0.10, 0.10]} />
        </mesh>
      ))}

      {/* Roof — pyramidal */}
      <mesh position={[0, 3.8, 0]} material={ROOF} castShadow>
        <coneGeometry args={[2.2, 1.2, 8]} />
      </mesh>
      {/* Finial */}
      <mesh position={[0, 4.5, 0]} material={WOOD_DARK}>
        <sphereGeometry args={[0.12, 6, 5]} />
      </mesh>

      {/* Side rails — lower decorative */}
      {[[-1.6, 0.5, 0], [1.6, 0.5, 0], [0, 0.5, -1.6], [0, 0.5, 1.6]].map((p, i) => (
        <mesh key={`rl${i}`} position={p} material={WOOD}>
          <boxGeometry args={i < 2 ? [0.06, 0.06, 3.2] : [3.2, 0.06, 0.06]} />
        </mesh>
      ))}
    </group>
  )
}

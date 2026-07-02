import { useRef, useMemo } from 'react'
import { Canvas, useFrame } from '@react-three/fiber'
import { Text3D, OrbitControls, Float } from '@react-three/drei'
import * as THREE from 'three'

/* ─── 3D Content ────────────────────────────────────────────────────────── */
function SceneContent() {
  const groupRef = useRef()
  const particlesRef = useRef()

  /* particle galaxy — 2000 points in a logarithmic spiral */
  const particles = useMemo(() => {
    const count = 2000
    const positions = new Float32Array(count * 3)
    const sizes = new Float32Array(count)
    const colors = new Float32Array(count * 3)
    for (let i = 0; i < count; i++) {
      const t = i / count
      const radius = 1.5 + t * 4
      const angle = t * Math.PI * 8
      const height = (t - 0.5) * 1.5
      positions[i * 3] = Math.cos(angle) * radius
      positions[i * 3 + 1] = height + Math.sin(angle * 2) * 0.3
      positions[i * 3 + 2] = Math.sin(angle) * radius
      sizes[i] = 0.02 + t * 0.06
      const brightness = 0.3 + t * 0.5
      colors[i * 3] = brightness
      colors[i * 3 + 1] = brightness
      colors[i * 3 + 2] = brightness * (0.8 + t * 0.2)
    }
    const geo = new THREE.BufferGeometry()
    geo.setAttribute('position', new THREE.BufferAttribute(positions, 3))
    geo.setAttribute('size', new THREE.BufferAttribute(sizes, 1))
    geo.setAttribute('color', new THREE.BufferAttribute(colors, 3))
    return geo
  }, [])

  useFrame((_, delta) => {
    if (groupRef.current) groupRef.current.rotation.y += delta * 0.06
    if (particlesRef.current) {
      particlesRef.current.rotation.y += delta * 0.015
      particlesRef.current.rotation.x += delta * 0.003
    }
  })

  return (
    <>
      <ambientLight intensity={0.2} />
      <directionalLight position={[5, 5, 5]} intensity={0.6} />
      <directionalLight position={[-3, 2, -4]} intensity={0.4} color="#4466ff" />
      <pointLight position={[0, 1, 2]} intensity={0.3} color="#8888ff" />

      {/* particle galaxy */}
      <points ref={particlesRef} geometry={particles}>
        <pointsMaterial
          size={0.04}
          vertexColors
          transparent
          opacity={0.7}
          blending={THREE.AdditiveBlending}
          depthWrite={false}
          sizeAttenuation
        />
      </points>

      {/* ORVE 3D text */}
      <group ref={groupRef} position={[0, 0, 0]}>
        <Float speed={0.5} rotationIntensity={0.04} floatIntensity={0.3}>
          <Text3D
            font="/fonts/helvetiker_bold.json"
            size={0.8}
            height={0.15}
            curveSegments={8}
            position={[-2.6, -0.4, 0]}
          >
            ORVE
            <meshStandardMaterial
              color="#ffffff"
              metalness={0.3}
              roughness={0.2}
              emissive="#222244"
              emissiveIntensity={0.1}
            />
          </Text3D>
        </Float>

        {/* ring */}
        <mesh position={[0, 0.2, 0]} rotation={[Math.PI / 2, 0, 0]}>
          <ringGeometry args={[1.8, 2.0, 64]} />
          <meshBasicMaterial
            color="#4466ff"
            transparent
            opacity={0.06}
            side={THREE.DoubleSide}
          />
        </mesh>

        {/* floating geometric shapes */}
        {[
          { pos: [2.5, 1.2, -0.5], color: '#6644ff', size: 0.12 },
          { pos: [-2.8, -1.0, 0.8], color: '#4466ff', size: 0.08 },
          { pos: [1.5, -1.5, 1.2], color: '#8844ff', size: 0.1 },
          { pos: [-1.8, 1.8, -0.3], color: '#3366ff', size: 0.06 },
        ].map((s, i) => (
          <Float key={i} speed={0.8 + i * 0.2} rotationIntensity={0.2} floatIntensity={0.5}>
            <mesh position={s.pos}>
              <icosahedronGeometry args={[s.size, 0]} />
              <meshStandardMaterial
                color={s.color}
                metalness={0.8}
                roughness={0.2}
                transparent
                opacity={0.4}
              />
            </mesh>
          </Float>
        ))}
      </group>
    </>
  )
}

/* ─── Scene Canvas ──────────────────────────────────────────────────────── */
export default function Scene3D({ scrollY = 0 }) {
  return (
    <Canvas
      camera={{ position: [0, 0.5, 5], fov: 45, near: 0.1, far: 20 }}
      gl={{ alpha: true, antialias: true }}
      onCreated={(state) => { state.gl.setClearColor(0x000000, 0) }}
      style={{
        position: 'absolute',
        inset: 0,
        width: '100%',
        height: '100%',
        pointerEvents: 'auto',
      }}
    >
      <SceneContent />
      <OrbitControls
        enableZoom={false}
        enablePan={false}
        maxPolarAngle={Math.PI / 2.2}
        minPolarAngle={Math.PI / 4}
        autoRotate
        autoRotateSpeed={0.8}
        rotateSpeed={0.4}
      />
    </Canvas>
  )
}

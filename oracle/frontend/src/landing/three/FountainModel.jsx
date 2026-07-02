import { Component, useMemo, Suspense } from 'react'
import { useLoader } from '@react-three/fiber'
import { FBXLoader } from 'three-stdlib'
import { useTexture } from '@react-three/drei'
import { Box3, Vector3, MeshPhysicalMaterial, CircleGeometry } from 'three'
import { Fountain } from './FountainSystem'

const _size = new Vector3()
const _center = new Vector3()

const WATER_MAT = new MeshPhysicalMaterial({
  color: '#b8e8ff',
  roughness: 0.04,
  metalness: 0.10,
  transparent: true,
  opacity: 0.65,
  depthWrite: false,
})

function FountainModelInner({ position, scale }) {
  const fbx = useLoader(FBXLoader, '/models/fountain/fontana.fbx')
  const tex = useTexture('/models/fountain/TEXTURE_multicolor.png')

  const { autoScale, yOffset, waterY, waterR } = useMemo(() => {
    const box = new Box3().setFromObject(fbx)
    box.getSize(_size)
    const maxDim = Math.max(_size.x, _size.y, _size.z)
    const s = maxDim > 0 ? 2.8 / maxDim : 1
    const offset = -box.min.y * s + 0.05
    // Water surface: ~85% up the model height
    const h = _size.y * s
    const w = Math.max(_size.x, _size.z) * s
    return { autoScale: s, yOffset: offset, waterY: h * 0.85, waterR: w * 0.12 }
  }, [fbx])

  const cloned = useMemo(() => {
    const root = fbx.clone(true)
    root.traverse((child) => {
      if (child.isMesh) {
        if (child.material) {
          const mat = child.material.clone()
          mat.map = tex
          mat.polygonOffset = true
          mat.polygonOffsetFactor = -1
          mat.polygonOffsetUnit = -1
          mat.needsUpdate = true
          child.material = mat
        }
        child.castShadow = true
        child.receiveShadow = true
      }
    })
    return root
  }, [fbx, tex])

  const waterGeo = useMemo(() => new CircleGeometry(waterR, 32), [waterR])

  return (
    <group position={position} scale={scale * autoScale}>
      <primitive object={cloned} position={[0, yOffset, 0]} />
      <mesh geometry={waterGeo} material={WATER_MAT} position={[0, yOffset + waterY, 0]} rotation={[-Math.PI / 2, 0, 0]} />
    </group>
  )
}

class ModelErrorBoundary extends Component {
  constructor(props) { super(props); this.state = { errored: false } }
  static getDerivedStateFromError() { return { errored: true } }
  render() {
    if (this.state.errored) {
      return (
        <group position={this.props.position} scale={this.props.scale}>
          <Fountain position={[0, 0, 0]} />
        </group>
      )
    }
    return this.props.children
  }
}

export function FountainModel({ position, scale = 1 }) {
  return (
    <ModelErrorBoundary position={position} scale={scale}>
      <Suspense fallback={
        <group position={position} scale={scale}>
          <Fountain position={[0, 0, 0]} />
        </group>
      }>
        <FountainModelInner position={position} scale={scale} />
      </Suspense>
    </ModelErrorBoundary>
  )
}

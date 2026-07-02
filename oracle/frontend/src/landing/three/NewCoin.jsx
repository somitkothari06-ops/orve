import { useEffect, useRef, useState } from 'react'
import * as THREE from 'three'
import { Coin } from './Coin'

export function NewCoin() {
  const groupRef = useRef()
  const [ready, setReady] = useState(false)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let mounted = true
    import('three/examples/jsm/loaders/GLTFLoader.js').then(({ GLTFLoader }) => {
      if (!mounted) return
      const loader = new GLTFLoader()
      loader.load(
        '/models/coin/model.gltf',
        (gltf) => {
          if (!mounted || !groupRef.current) return
          try {
            const copy = gltf.scene.clone(true)
            const box = new THREE.Box3().setFromObject(copy)
            const size = box.getSize(new THREE.Vector3())
            const s = 2 / Math.max(size.x, size.y, size.z)
            copy.scale.setScalar(s)
            copy.rotation.x = -Math.PI / 2
            // Recompute bounding box after rotation to center correctly
            const box2 = new THREE.Box3().setFromObject(copy)
            const center2 = box2.getCenter(new THREE.Vector3())
            copy.position.sub(center2)
            copy.traverse(child => {
              if (child.isMesh) {
                child.castShadow = true
                child.receiveShadow = true
              }
            })
            while (groupRef.current.children.length > 0) {
              groupRef.current.remove(groupRef.current.children[0])
            }
            groupRef.current.add(copy)
            if (mounted) setReady(true)
          } catch (e) {
            console.error('Coin model process error:', e)
            if (mounted) setFailed(true)
          }
        },
        undefined,
        (err) => {
          console.error('Coin model load error:', err)
          if (mounted) setFailed(true)
        }
      )
    }).catch(e => {
      console.error('Coin GLTFLoader import error:', e)
      if (mounted) setFailed(true)
    })
    return () => { mounted = false }
  }, [])

  return (
    <group ref={groupRef}>
      {!ready && !failed ? null : failed ? <Coin /> : null}
    </group>
  )
}

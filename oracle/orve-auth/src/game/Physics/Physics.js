import * as THREE from 'three'
import RAPIER from '@dimforge/rapier3d-compat'

export class Physics {
  constructor() {
    this.world = null
  }

  init() {
    this.world = new RAPIER.World({ x: 0, y: -9.81, z: 0 })
  }

  createGround(width, depth, height = 0) {
    if (!this.world) return null
    const colliderDesc = RAPIER.ColliderDesc.cuboid(width / 2, 0.5, depth / 2)
      .setTranslation(0, height - 0.5, 0)
    return this.world.createCollider(colliderDesc)
  }

  createStaticBox(position, halfExtents) {
    if (!this.world) return null
    const colliderDesc = RAPIER.ColliderDesc.cuboid(halfExtents.x, halfExtents.y, halfExtents.z)
      .setTranslation(position.x, position.y, position.z)
    return this.world.createCollider(colliderDesc)
  }

  createDynamicBody(position, halfExtents, mass = 1) {
    if (!this.world) return null
    const bodyDesc = RAPIER.RigidBodyDesc.dynamic()
      .setTranslation(position.x, position.y, position.z)
      .setCanSleep(false)
    const body = this.world.createRigidBody(bodyDesc)
    const colliderDesc = RAPIER.ColliderDesc.cuboid(halfExtents.x, halfExtents.y, halfExtents.z)
      .setMass(mass)
      .setRestitution(0.1)
      .setFriction(0.5)
    this.world.createCollider(colliderDesc, body)
    return body
  }

  step() {
    if (this.world) this.world.step()
  }

  destroy() {
    if (this.world) this.world.free()
  }
}

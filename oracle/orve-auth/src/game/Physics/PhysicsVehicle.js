import * as THREE from 'three'
import RAPIER from '@dimforge/rapier3d-compat'

export class PhysicsVehicle {
  constructor(physics, position = { x: 0, y: 2, z: 0 }) {
    this.physics = physics
    this.engineForce = 0
    this.steeringAngle = 0
    this.brakeForce = 0
    this.forwardSpeed = 0
    this.sideSpeed = 0
    this.xzSpeed = 0

    this._position = { x: position.x, y: position.y, z: position.z }
    this._rotation = { x: 0, y: 0, z: 0, w: 1 }

    this.chassis = physics.createDynamicBody(position, { x: 0.6, y: 0.2, z: 1.0 }, 1.5)
  }

  get position() { return this._position }
  get rotation() { return this._rotation }

  setEngineForce(force) { this.engineForce = force }
  setSteering(angle) { this.steeringAngle = angle * 0.2 }
  setBrake(force) { this.brakeForce = force }

  applySuspensionForces() {
    if (!this.chassis) return

    // Clone translation/rotation (read-only, safe at any time)
    const pos = { ...this.chassis.translation() }
    const rot = { ...this.chassis.rotation() }
    this._position = pos
    this._rotation = rot

    // Read current velocity — will re-read after each mutation
    let linvel = { ...this.chassis.linvel() }

    const quat = new THREE.Quaternion(rot.x, rot.y, rot.z, rot.w)
    const forward = new THREE.Vector3(0, 0, 1).applyQuaternion(quat)
    const right = new THREE.Vector3(1, 0, 0).applyQuaternion(quat)

    const localVel = new THREE.Vector3(linvel.x, linvel.y, linvel.z)
    this.forwardSpeed = localVel.dot(forward)
    this.sideSpeed = localVel.dot(right)
    this.xzSpeed = Math.sqrt(linvel.x * linvel.x + linvel.z * linvel.z)

    // --- Apply engine impulse first (adds to velocity) ---
    if (this.engineForce !== 0) {
      this.chassis.applyImpulse(
        { x: forward.x * this.engineForce * 0.5, y: 0, z: forward.z * this.engineForce * 0.5 },
        true
      )
      // Re-read velocity after impulse so downstream ops see the new value
      linvel = { ...this.chassis.linvel() }
    }

    // --- Brake (multiply current velocity) ---
    if (this.brakeForce > 0) {
      linvel = { x: linvel.x * 0.92, y: linvel.y, z: linvel.z * 0.92 }
      this.chassis.setLinvel(linvel, true)
    }

    // --- Steering ---
    if (this.steeringAngle !== 0) {
      const speed = Math.sqrt(linvel.x * linvel.x + linvel.z * linvel.z)
      if (speed > 0.3) {
        const turnRate = this.steeringAngle * Math.min(speed * 0.08, 4)
        this.chassis.applyTorqueImpulse({ x: 0, y: turnRate, z: 0 }, true)
      }
    }

    // --- Combined drag + speed limit (compute final velocity in JS) ---
    const speed = Math.sqrt(linvel.x * linvel.x + linvel.z * linvel.z)
    if (speed > 0.1) {
      let vx = linvel.x * 0.97
      let vz = linvel.z * 0.97
      const newSpeed = Math.sqrt(vx * vx + vz * vz)
      if (newSpeed > 12) {
        const s = 12 / newSpeed
        vx *= s
        vz *= s
      }
      this.chassis.setLinvel({ x: vx, y: linvel.y, z: vz }, true)
    }
  }

  reset(position = { x: 0, y: 2, z: 0 }) {
    if (!this.chassis) return
    this.chassis.setTranslation(position, true)
    this.chassis.setLinvel({ x: 0, y: 0, z: 0 }, true)
    this.chassis.setAngvel({ x: 0, y: 0, z: 0 }, true)
    this._position = { ...position }
    this._rotation = { x: 0, y: 0, z: 0, w: 1 }
  }
}

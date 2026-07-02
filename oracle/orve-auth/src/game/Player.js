import * as THREE from 'three'

export class Player {
  constructor(game) {
    this.game = game
    this.accelerating = 0
    this.steering = 0
    this.braking = 0

    this.position = new THREE.Vector3()
    this.quaternion = new THREE.Quaternion()
  }

  update() {
    const { keys } = this.game.inputs

    this.accelerating = 0
    this.steering = 0
    this.braking = 0

    if (keys['ArrowUp'] || keys['KeyW']) this.accelerating += 1
    if (keys['ArrowDown'] || keys['KeyS']) this.accelerating -= 1
    if (keys['ArrowLeft'] || keys['KeyA']) this.steering += 1
    if (keys['ArrowRight'] || keys['KeyD']) this.steering -= 1
    if (keys['KeyB'] || keys['ControlLeft']) this.braking = 1
    if (keys['ShiftLeft'] || keys['ShiftRight']) this.accelerating *= 2

    const vehicle = this.game.physicalVehicle
    vehicle.setEngineForce(this.accelerating * 10)
    vehicle.setSteering(this.steering)
    vehicle.setBrake(this.braking)
    vehicle.applySuspensionForces()

    const pos = vehicle.position
    this.position.set(pos.x, pos.y, pos.z)

    const rot = vehicle.rotation
    this.quaternion.set(rot.x, rot.y, rot.z, rot.w)
  }

  respawn() {
    this.game.physicalVehicle.reset()
  }
}

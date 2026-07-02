import * as THREE from 'three'
import RAPIER from '@dimforge/rapier3d-compat'
import { Time } from './Time.js'
import { Inputs } from './Inputs.js'
import { Rendering } from './Rendering.js'
import { Player } from './Player.js'
import { Physics } from './Physics/Physics.js'
import { PhysicsVehicle } from './Physics/PhysicsVehicle.js'
import { World } from './World/World.js'

export class Game {
  constructor(container, callbacks = {}) {
    this.container = container
    this.callbacks = callbacks
    this.onActiveBuilding = callbacks.onActiveBuilding || null
    this.onInteract = callbacks.onInteract || null
    this.running = false
    this.rafId = null
    this.ready = false
  }

  async init() {
    try {
      await RAPIER.init({})

      this.time = new Time()
      this.inputs = new Inputs()
      this.rendering = new Rendering(this.container)
      this.physics = new Physics()
      this.physics.init()
      this.physicalVehicle = new PhysicsVehicle(this.physics)
      this.player = new Player(this)
      this.world = new World(this)

      this.physics.createGround(80, 80, 0)
      this.world.init()

      window.addEventListener('keydown', (e) => {
        if (e.code === 'KeyR') this.player.respawn()
        if (e.code === 'KeyE' && this.world.activeBuilding && this.onInteract) {
          this.onInteract(this.world.activeBuilding.name, this.world.activeBuilding.route)
        }
      })

      this.ready = true
      this.running = true
      this.loop()
    } catch (err) {
      console.error('Game init failed:', err)
      throw err
    }
  }

  loop() {
    if (!this.running || !this.ready) return

    try {
      this.time.update()
      const delta = this.time.delta

      this.player.update()
      this.physics.step()
      this.world.update(delta)

      const vehicle = this.physicalVehicle
      this.world.updateCarVisual(vehicle.position, vehicle.rotation)
      this.updateCamera(delta)

      // Auto-enter if car stays in zone > 1.5s
      if (this.world.activeBuilding && this.world.activeBuilding.entryTime > 1.5 && this.onInteract) {
        this.onInteract(this.world.activeBuilding.name, this.world.activeBuilding.route)
        this.world.activeBuilding.entryTime = -999 // prevent re-trigger
      }

      this.rendering.render()
      this.inputs.update()
    } catch (err) {
      console.error('Game loop error:', err)
      this.running = false
    }

    this.rafId = requestAnimationFrame(() => this.loop())
  }

  updateCamera(delta) {
    const pos = this.physicalVehicle.position
    const cam = this.rendering.camera

    const targetPos = new THREE.Vector3(pos.x, pos.y + 1, pos.z)
    const camPos = new THREE.Vector3(pos.x, pos.y + 3.5, pos.z + 7)

    cam.position.lerp(camPos, delta * 3)
    cam.lookAt(targetPos)
  }

  destroy() {
    this.running = false
    if (this.rafId) cancelAnimationFrame(this.rafId)
    if (this.inputs) this.inputs.destroy()
    if (this.rendering) this.rendering.destroy()
    if (this.physics) this.physics.destroy()
  }
}

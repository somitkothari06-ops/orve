import * as THREE from 'three'

export class World {
  constructor(game) {
    this.game = game
    this.scene = game.rendering.scene
    this.buildings = []
    this.lights = []
    this.activeBuilding = null
    this.prevActiveBuilding = null
    this.entryTimer = 0
  }

  init() {
    this.createLights()
    this.createGround()
    this.createWalls()
    this.createBuildings()
    this.createCarVisual()
  }

  createWalls() {
    const wallMat = new THREE.MeshStandardMaterial({
      color: 0x222244,
      emissive: 0x4444aa,
      emissiveIntensity: 0.1,
      transparent: true,
      opacity: 0.3,
      roughness: 0.5,
      metalness: 0.3,
    })

    const wallHeight = 1.2
    const halfSize = 39
    const thickness = 0.4

    const walls = [
      { x: 0, z: -halfSize, sx: 80, sz: thickness },
      { x: 0, z: halfSize, sx: 80, sz: thickness },
      { x: -halfSize, z: 0, sx: thickness, sz: 80 },
      { x: halfSize, z: 0, sx: thickness, sz: 80 },
    ]

    walls.forEach((w) => {
      const geo = new THREE.BoxGeometry(w.sx, wallHeight, w.sz)
      const mesh = new THREE.Mesh(geo, wallMat)
      mesh.position.set(w.x, wallHeight / 2, w.z)
      mesh.receiveShadow = true
      this.scene.add(mesh)

      this.game.physics.createStaticBox(
        { x: w.x, y: wallHeight / 2, z: w.z },
        { x: w.sx / 2, y: wallHeight / 2, z: w.sz / 2 }
      )
    })
  }

  createLights() {
    const ambient = new THREE.AmbientLight(0x3355aa, 1.2)
    this.scene.add(ambient)

    const dirLight = new THREE.DirectionalLight(0xffddbb, 5)
    dirLight.position.set(20, 30, 10)
    dirLight.castShadow = true
    dirLight.shadow.mapSize.width = 2048
    dirLight.shadow.mapSize.height = 2048
    dirLight.shadow.camera.near = 0.5
    dirLight.shadow.camera.far = 80
    dirLight.shadow.camera.left = -40
    dirLight.shadow.camera.right = 40
    dirLight.shadow.camera.top = 40
    dirLight.shadow.camera.bottom = -40
    this.scene.add(dirLight)
    this.lights.push(dirLight)

    const fill = new THREE.DirectionalLight(0x4466ff, 0.5)
    fill.position.set(-10, 10, -10)
    this.scene.add(fill)
    this.lights.push(fill)

    const hemi = new THREE.HemisphereLight(0x4466ff, 0x050510, 0.3)
    this.scene.add(hemi)
  }

  createGround() {
    const groundGeo = new THREE.PlaneGeometry(80, 80)
    const groundMat = new THREE.MeshStandardMaterial({
      color: 0x0a0a14,
      roughness: 0.9,
      metalness: 0.1,
    })
    const ground = new THREE.Mesh(groundGeo, groundMat)
    ground.rotation.x = -Math.PI / 2
    ground.position.y = 0
    ground.receiveShadow = true
    this.scene.add(ground)

    const gridHelper = new THREE.GridHelper(80, 40, 0x222244, 0x111833)
    gridHelper.position.y = 0.01
    this.scene.add(gridHelper)
  }

  createLabelSprite(text) {
    const canvas = document.createElement('canvas')
    canvas.width = 512
    canvas.height = 96
    const ctx = canvas.getContext('2d')

    ctx.clearRect(0, 0, 512, 96)

    ctx.shadowColor = 'rgba(0,0,0,0.8)'
    ctx.shadowBlur = 12
    ctx.shadowOffsetY = 2

    ctx.fillStyle = 'rgba(10,10,20,0.75)'
    const r = 16
    ctx.beginPath()
    ctx.moveTo(r, 0)
    ctx.lineTo(512 - r, 0)
    ctx.quadraticCurveTo(512, 0, 512, r)
    ctx.lineTo(512, 96 - r)
    ctx.quadraticCurveTo(512, 96, 512 - r, 96)
    ctx.lineTo(r, 96)
    ctx.quadraticCurveTo(0, 96, 0, 96 - r)
    ctx.lineTo(0, r)
    ctx.quadraticCurveTo(0, 0, r, 0)
    ctx.closePath()
    ctx.fill()

    ctx.shadowBlur = 0
    ctx.fillStyle = '#e5e2e1'
    ctx.font = 'bold 36px Inter, sans-serif'
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.fillText(text, 256, 48)

    const texture = new THREE.CanvasTexture(canvas)
    texture.needsUpdate = true
    const mat = new THREE.SpriteMaterial({
      map: texture,
      transparent: true,
      depthTest: false,
      depthWrite: false,
      opacity: 0,
    })
    const sprite = new THREE.Sprite(mat)
    sprite.scale.set(4, 0.75, 1)
    sprite.visible = false
    return sprite
  }

  createBuildings() {
    const features = [
      { name: 'VALUATION', route: '/oracle', pos: [-12, 0, -8], color: 0x4466ff, h: 4, label: 'Fair Value · DCF · Multiples ❖' },
      { name: 'TUNE', route: '/oracle', pos: [12, 0, -8], color: 0xff8844, h: 3, label: 'WACC · Growth · Margins ✦' },
      { name: 'TRENDS', route: '/oracle', pos: [-12, 0, 8], color: 0x44ff88, h: 3.5, label: 'RSI · MACD · Bollinger ▲' },
      { name: 'STORY', route: '/oracle', pos: [12, 0, 8], color: 0xaa66ff, h: 2.5, label: 'LLM Narrative · Thesis ✦' },
      { name: 'VEDA', route: '/veda', pos: [0, 0, -12], color: 0xff4466, h: 3.5, label: 'Universe · Portfolio · Ranking ❖' },
      { name: 'SNAPSHOT', route: '/oracle', pos: [0, 0, 12], color: 0xffffff, h: 1.5, label: 'Executive Summary ✦' },
    ]

    features.forEach((f) => {
      const group = new THREE.Group()
      group.position.set(f.pos[0], 0, f.pos[2])

      const geo = new THREE.BoxGeometry(2.5, f.h, 2.5)
      const mat = new THREE.MeshStandardMaterial({
        color: f.color,
        metalness: 0.3,
        roughness: 0.4,
        emissive: f.color,
        emissiveIntensity: 0.05,
      })
      const mesh = new THREE.Mesh(geo, mat)
      mesh.position.y = f.h / 2
      mesh.castShadow = true
      mesh.receiveShadow = true
      group.add(mesh)

      const roofGeo = new THREE.BoxGeometry(2.7, 0.1, 2.7)
      const roofMat = new THREE.MeshStandardMaterial({
        color: f.color,
        emissive: f.color,
        emissiveIntensity: 0.3,
        transparent: true,
        opacity: 0.6,
      })
      const roof = new THREE.Mesh(roofGeo, roofMat)
      roof.position.y = f.h + 0.05
      group.add(roof)

      const ringGeo = new THREE.RingGeometry(1.8, 2.0, 32)
      const ringMat = new THREE.MeshBasicMaterial({
        color: f.color,
        transparent: true,
        opacity: 0.2,
        side: THREE.DoubleSide,
      })
      const ring = new THREE.Mesh(ringGeo, ringMat)
      ring.rotation.x = -Math.PI / 2
      ring.position.y = 0.1
      group.add(ring)

      // Interaction zone ring (invisible, under ground)
      const zoneGeo = new THREE.RingGeometry(0.1, 3.5, 24)
      const zoneMat = new THREE.MeshBasicMaterial({
        color: f.color,
        transparent: true,
        opacity: 0,
        side: THREE.DoubleSide,
      })
      const zone = new THREE.Mesh(zoneGeo, zoneMat)
      zone.rotation.x = -Math.PI / 2
      zone.position.y = 0.02
      group.add(zone)

      this.scene.add(group)

      // Label sprite
      const labelSprite = this.createLabelSprite(f.label)

      this.buildings.push({
        group,
        mesh,
        roof,
        ring,
        ringMat,
        zone,
        zoneMat,
        labelSprite,
        name: f.name,
        route: f.route,
        position: new THREE.Vector3(f.pos[0], 0, f.pos[2]),
        radius: 3.5,
        active: false,
        entryTime: 0,
        baseEmissive: f.color,
      })
    })

    this.createCenterMonument()
  }

  createCenterMonument() {
    const g = new THREE.Group()
    g.position.set(0, 0, 0)

    const pedGeo = new THREE.CylinderGeometry(1.2, 1.5, 0.4, 8)
    const pedMat = new THREE.MeshStandardMaterial({
      color: 0x8888ff,
      metalness: 0.8,
      roughness: 0.2,
      emissive: 0x4466ff,
      emissiveIntensity: 0.1,
    })
    const pedestal = new THREE.Mesh(pedGeo, pedMat)
    pedestal.position.y = 0.2
    pedestal.receiveShadow = true
    g.add(pedestal)

    const pillarGeo = new THREE.CylinderGeometry(0.15, 0.15, 2.0, 8)
    const pillarMat = new THREE.MeshStandardMaterial({
      color: 0x8888ff,
      emissive: 0x4466ff,
      emissiveIntensity: 0.3,
    })
    const pillar = new THREE.Mesh(pillarGeo, pillarMat)
    pillar.position.y = 1.2
    g.add(pillar)

    for (let i = 0; i < 3; i++) {
      const ringGeo = new THREE.TorusGeometry(0.5 + i * 0.15, 0.02, 8, 24)
      const ringMat = new THREE.MeshBasicMaterial({
        color: 0x6688ff,
        transparent: true,
        opacity: 0.3 - i * 0.08,
      })
      const ring = new THREE.Mesh(ringGeo, ringMat)
      ring.position.y = 0.8 + i * 0.4
      ring.rotation.x = Math.PI / 2
      ring.rotation.z = i * 0.5
      g.add(ring)
    }

    const sphereGeo = new THREE.SphereGeometry(0.2, 12, 12)
    const sphereMat = new THREE.MeshStandardMaterial({
      color: 0xffffff,
      emissive: 0x6688ff,
      emissiveIntensity: 0.5,
    })
    const sphere = new THREE.Mesh(sphereGeo, sphereMat)
    sphere.position.y = 2.2
    g.add(sphere)

    const pl = new THREE.PointLight(0x6688ff, 0.5, 8)
    pl.position.y = 2.5
    g.add(pl)

    this.scene.add(g)
  }

  createCarVisual() {
    this.carGroup = new THREE.Group()

    const bodyMat = new THREE.MeshStandardMaterial({ color: 0xeeedff, metalness: 0.7, roughness: 0.2 })
    const darkMat = new THREE.MeshStandardMaterial({ color: 0x1a1a2a, metalness: 0.3, roughness: 0.8 })
    const chromeMat = new THREE.MeshStandardMaterial({ color: 0xcccddd, metalness: 0.9, roughness: 0.1 })
    const glassMat = new THREE.MeshStandardMaterial({ color: 0x88bbff, metalness: 0.05, roughness: 0.05, transparent: true, opacity: 0.35 })
    const redMat = new THREE.MeshStandardMaterial({ color: 0xff2244, emissive: 0xff2244, emissiveIntensity: 0.4 })
    const whiteMat = new THREE.MeshBasicMaterial({ color: 0xffffff })

    const body = new THREE.Mesh(new THREE.BoxGeometry(1.3, 0.22, 2.4), bodyMat)
    body.position.y = 0.22
    body.castShadow = true
    this.carGroup.add(body)

    const under = new THREE.Mesh(new THREE.BoxGeometry(1.2, 0.05, 2.3), darkMat)
    under.position.y = 0.05
    this.carGroup.add(under)

    const cabin = new THREE.Mesh(new THREE.BoxGeometry(0.95, 0.28, 0.85), glassMat)
    cabin.position.set(0, 0.5, -0.15)
    this.carGroup.add(cabin)

    const ws = new THREE.Mesh(new THREE.BoxGeometry(0.85, 0.3, 0.05), glassMat)
    ws.position.set(0, 0.52, 0.25)
    ws.rotation.x = 0.35
    this.carGroup.add(ws)

    const rw = new THREE.Mesh(new THREE.BoxGeometry(0.8, 0.25, 0.05), glassMat)
    rw.position.set(0, 0.48, -0.55)
    rw.rotation.x = -0.3
    this.carGroup.add(rw)

    const fb = new THREE.Mesh(new THREE.BoxGeometry(1.2, 0.1, 0.1), darkMat)
    fb.position.set(0, 0.12, 1.24)
    this.carGroup.add(fb)

    const rb = new THREE.Mesh(new THREE.BoxGeometry(1.2, 0.1, 0.1), darkMat)
    rb.position.set(0, 0.12, -1.24)
    this.carGroup.add(rb)

    const hood = new THREE.Mesh(new THREE.BoxGeometry(0.7, 0.02, 0.5), chromeMat)
    hood.position.set(0, 0.34, 0.6)
    this.carGroup.add(hood)

    const split = new THREE.Mesh(new THREE.BoxGeometry(0.9, 0.03, 0.08), darkMat)
    split.position.set(0, 0.03, 1.24)
    this.carGroup.add(split)

    const diff = new THREE.Mesh(new THREE.BoxGeometry(0.8, 0.06, 0.12), darkMat)
    diff.position.set(0, 0.04, -1.23)
    this.carGroup.add(diff)

    const hlL = new THREE.Mesh(new THREE.SphereGeometry(0.06, 8, 8), whiteMat)
    hlL.position.set(-0.4, 0.2, 1.22)
    this.carGroup.add(hlL)
    const hlR = new THREE.Mesh(new THREE.SphereGeometry(0.06, 8, 8), whiteMat)
    hlR.position.set(0.4, 0.2, 1.22)
    this.carGroup.add(hlR)

    const tlL = new THREE.Mesh(new THREE.SphereGeometry(0.06, 8, 8), redMat)
    tlL.position.set(-0.4, 0.2, -1.22)
    this.carGroup.add(tlL)
    const tlR = new THREE.Mesh(new THREE.SphereGeometry(0.06, 8, 8), redMat)
    tlR.position.set(0.4, 0.2, -1.22)
    this.carGroup.add(tlR)

    const spoiler = new THREE.Mesh(new THREE.BoxGeometry(0.85, 0.05, 0.18), darkMat)
    spoiler.position.set(0, 0.55, -1.05)
    this.carGroup.add(spoiler)

    const skirtL = new THREE.Mesh(new THREE.BoxGeometry(0.03, 0.06, 1.6), darkMat)
    skirtL.position.set(-0.68, 0.1, 0)
    this.carGroup.add(skirtL)
    const skirtR = new THREE.Mesh(new THREE.BoxGeometry(0.03, 0.06, 1.6), darkMat)
    skirtR.position.set(0.68, 0.1, 0)
    this.carGroup.add(skirtR)

    this.wheels = []
    const wheelPositions = [
      { x: -0.66, z: 0.78 }, { x: 0.66, z: 0.78 },
      { x: -0.66, z: -0.78 }, { x: 0.66, z: -0.78 },
    ]
    const tireMat = new THREE.MeshStandardMaterial({ color: 0x111111, roughness: 0.9 })
    const rimMat = new THREE.MeshStandardMaterial({ color: 0xcccddd, metalness: 0.9, roughness: 0.1 })

    wheelPositions.forEach((wp) => {
      const g = new THREE.Group()
      const tire = new THREE.Mesh(new THREE.CylinderGeometry(0.26, 0.26, 0.14, 12), tireMat)
      tire.rotation.z = Math.PI / 2
      g.add(tire)
      const rim = new THREE.Mesh(new THREE.CylinderGeometry(0.15, 0.15, 0.15, 8), rimMat)
      rim.rotation.z = Math.PI / 2
      g.add(rim)
      g.position.set(wp.x, 0.08, wp.z)
      this.carGroup.add(g)
      this.wheels.push(g)
    })

    this.scene.add(this.carGroup)
  }

  updateCarVisual(physicsPos, physicsRot) {
    if (!this.carGroup) return
    this.carGroup.position.set(physicsPos.x, physicsPos.y - 0.1, physicsPos.z)
    this.carGroup.quaternion.set(physicsRot.x, physicsRot.y, physicsRot.z, physicsRot.w)

    const speed = this.game.physicalVehicle.xzSpeed || 0.001
    this.wheels.forEach((w) => {
      w.children.forEach((child) => {
        child.rotation.x += speed * 0.05
      })
    })
  }

  update(delta) {
    const carPos = this.game.physicalVehicle.position
    let closestBuilding = null
    let closestDist = Infinity

    this.buildings.forEach((b, i) => {
      const dx = carPos.x - b.position.x
      const dz = carPos.z - b.position.z
      const dist = Math.sqrt(dx * dx + dz * dz)

      // Proximity check
      const wasActive = b.active
      b.active = dist < b.radius

      // Entry timer
      if (b.active && !wasActive) {
        b.entryTime = 0
      }
      if (b.active) {
        b.entryTime += delta
      } else {
        b.entryTime = 0
      }

      // Track closest for active building
      if (b.active && dist < closestDist) {
        closestDist = dist
        closestBuilding = b
      }

      // Building glow
      const intensity = b.active ? (0.3 + Math.sin(Date.now() * 0.003 + i) * 0.15) : 0.05
      b.mesh.material.emissiveIntensity = intensity
      b.roof.material.emissiveIntensity = b.active ? 0.8 : 0.3
      b.roof.material.opacity = b.active ? 1 : 0.6

      // Zone ring visibility
      b.zoneMat.opacity = b.active ? 0.15 : 0

      // Label sprite
      if (b.labelSprite) {
        b.labelSprite.position.set(b.position.x, b.mesh.position.y + 3, b.position.z)
        if (b.active) {
          if (!b.labelSprite.parent) this.scene.add(b.labelSprite)
          b.labelSprite.visible = true
          b.labelSprite.material.opacity = Math.min(b.labelSprite.material.opacity + delta * 3, 1)
          b.labelSprite.lookAt(this.game.rendering.camera.position)
        } else {
          b.labelSprite.material.opacity = Math.max(b.labelSprite.material.opacity - delta * 3, 0)
          if (b.labelSprite.material.opacity <= 0) b.labelSprite.visible = false
        }
      }

      // Ring animation (faster when active)
      const ring = b.ring
      if (ring) {
        ring.rotation.z += delta * (b.active ? 2 : 0.3 + i * 0.05)
      }
    })

    // Update active building
    this.prevActiveBuilding = this.activeBuilding
    this.activeBuilding = closestBuilding

    // Notify React via game callback
    if (this.game.onActiveBuilding && this.activeBuilding !== this.prevActiveBuilding) {
      this.game.onActiveBuilding(this.activeBuilding ? {
        name: this.activeBuilding.name,
        route: this.activeBuilding.route,
      } : null)
    }
  }
}

# Taste & Skills — 3D Game Engine Architecture

## Project Context
Bruno Simon-style 3D interactive hero for a finance landing page. Built with pure Three.js + Rapier3d physics. Eventually replaced because a car-racing city didn't serve an investing research terminal — but the engine itself is a solid reusable pattern library.

## When To Use This Pattern
- Landing pages that benefit from 3D interaction (product demos, portfolio sites, game showcases)
- **NOT** for professional/finance/saas pages where trust and clarity matter more than spectacle
- Great for: personal portfolio, creative agency, gaming-related products
- Bad for: fintech, legal, medical, enterprise B2B

## System Architecture

### Engine Layers
```
Game.js (lifecycle: init → loop → destroy)
├── Time.js         — delta/elapsed time (performance.now, capped at 0.05s)
├── Inputs.js       — keyboard state + preventDefault for game keys
├── Rendering.js    — WebGLRenderer + PerspectiveCamera + resize + fog
├── Physics/
│   ├── Physics.js  — Rapier3d World (init, step, destroy)
│   └── PhysicsVehicle.js — chassis body + force application
├── Player.js       — input → vehicle force mapping + respawn
└── World/
    └── World.js    — scene graph: ground, lights, buildings, car, animation
```

### Key Decision: Pure Three.js vs React Three Fiber
- **Pure Three.js** for the game engine (full control, no R3F overhead)
- **React only for the wrapper** (`GameScene.jsx`): creates a `<div ref>`, instantiates Game on mount, destroys on unmount via `useEffect`
- Engine has ZERO React dependencies — just THREE and Rapier3d
- This means the engine can be reused in any JS project (Vue, Svelte, vanilla)

### React Integration Pattern
```jsx
// GameScene.jsx
useEffect(() => {
  const game = new Game(container, { onActiveBuilding, onInteract })
  game.init()
  return () => game.destroy()
}, [onActiveBuilding, onInteract])
```

Pass callbacks for game→React communication. Never poll React state from the game loop — push via callbacks instead.

## Physics Engine: Rapier3d-compat

### Init
```js
await RAPIER.init({}) // pass empty object to suppress deprecation warning
const world = new RAPIER.World({ x: 0, y: -9.81, z: 0 }) // gravity
```

### CRITICAL: Rust Aliasing Bug
You CANNOT hold a reference to a RigidBody's `translation()`, `rotation()`, `linvel()`, or `angvel()` while calling mutation methods on the same body. Rapier's Rust backend panics with:
```
recursive use of an object detected which would lead to unsafe aliasing in rust
```

**Fix**: Always clone to plain JS objects immediately:
```js
// ✓ SAFE
const linvel = { ...this.chassis.linvel() }

// ✗ CRASHES
const linvel = this.chassis.linvel()
// later calls this.chassis.applyImpulse() — aliasing panic
```

### CRITICAL: Chain Velocity Operations Correctly
After `applyImpulse()`, re-read velocity before applying drag/brake:
```js
this.chassis.applyImpulse(impulse, true)
linvel = { ...this.chassis.linvel() } // re-read — velocity changed!

// Now use fresh linvel for drag/brake
this.chassis.setLinvel({ x: linvel.x * 0.97, y: linvel.y, z: linvel.z * 0.97 }, true)
```

Without re-reading, drag/speed-limit operate on stale pre-impulse velocity → car stutters.

### Vehicle Force Rules
| Operation | Method | Behavior |
|-----------|--------|----------|
| Engine | `applyImpulse(force, true)` | Adds to velocity (accumulative) |
| Brake | `setLinvel(vel, true)` | Replaces velocity entirely |
| Steering | `applyTorqueImpulse(torque, true)` | Adds angular velocity |
| Drag | `setLinvel(vel, true)` | Replaces velocity (compute in JS) |
| Speed limit | `setLinvel(vel, true)` | Clamp magnitude in JS, then set |

**Key insight**: `setLinvel` REPLACES velocity, it does not accumulate. Use `applyImpulse` for additive forces.

### Tuning Parameters (from working build)
```js
engineForce = 10              // per frame impulse (was 25 — too fast)
maxSpeed = 12                 // m/s (was 30 — way too fast)
drag = 0.97                   // per frame multiplier (was 0.985)
steeringAngle = angle * 0.2   // input multiplier (was 0.5 — oversteered)
turnRate = speed * 0.08       // capped at 4 (was speed*0.15, cap 8)
chassis weight = 1.5
```

## Input Handling

### Must-Have: preventDefault
Arrow keys scroll the page by default. Game keys need prevention:
```js
const GAME_KEYS = ['ArrowUp','ArrowDown','ArrowLeft','ArrowRight',
  'KeyW','KeyA','KeyS','KeyD','KeyE',
  'ShiftLeft','ShiftRight','ControlLeft','KeyB','KeyR']

window.addEventListener('keydown', (e) => {
  if (GAME_KEYS.includes(e.code)) e.preventDefault()
  ...
})
```

### Cleanup
Store handler references and remove in destroy():
```js
this._onKeyDown = (e) => { ... }
window.addEventListener('keydown', this._onKeyDown)

destroy() {
  window.removeEventListener('keydown', this._onKeyDown)
}
```

## Camera System
- Third-person follow: position behind + above car, lerp with `delta * 3`
- No OrbitControls — game loop drives camera
- Initial position: `(0, 6, -8)` looking at `(0, 0, 0)`
- Per-frame: `cam.position.lerp(targetPos, delta * 3)` then `cam.lookAt(carPos)`

## Car Model (Procedural Sports Sedan)
Built from ~20 Three.js primitives (no external models):
- Body shell + underbody + cabin + angled windshield/rear window
- Front/rear bumpers + splitter + diffuser + side skirts
- Chrome hood detail + rear spoiler
- Headlights (white emissive spheres) + taillights (red emissive spheres)
- Wheels: tire cylinder + rim cylinder in a group per corner
- Spin: increment child `rotation.x` by `speed * 0.05` per frame

## Building Proximity System
- Each building has `radius` (3.5) and `entryTime` counter
- When car enters radius:
  - Emissive pulse: `0.3 + sin(time * 0.003 + i) * 0.15`
  - Ring spin: 2× faster (was 0.3 rad/s)
  - Label sprite fades in above building
- Label sprite: Canvas text on rounded rect → THREE.CanvasTexture → THREE.Sprite
- After 1.5s in zone: auto-trigger navigation
- Key E: manual trigger

## Common Bugs & Fixes

| Symptom | Root Cause | Fix |
|---------|-----------|-----|
| Blank canvas/page | Rapier Rust aliasing crash | Clone rapier values to plain objects before mutation |
| Blank page (no React) | Stale `orve_token` in localStorage + broken auth redirect | Clear localStorage or fix `/app` route handler |
| Page scrolls on arrows | Missing `e.preventDefault()` in keydown | Add GAME_KEYS to preventDefault list |
| Car stutters | Drag/speed-limit using stale velocity | Re-read velocity after applyImpulse |
| Car turns too fast | steeringAngle multiplier 0.5, turn cap 8 | Reduce to 0.2 × speed*0.08, cap at 4 |
| Destroy crash | Undefined rendering/physics on unmount | Null-guard in destroy(): `if (this.rendering) ...` |
| Rapier init warning | `init()` called without args | `await RAPIER.init({})` |
| 3.16MB bundle | Three.js + Rapier WASM | Acceptable for desktop; code-split if needed |
| Building model starts at y=2 (floats) | Physics vehicle created at y=2, then falls | Normal — gravity pulls chassis to ground |

## Dependencies
- `three` — 3D rendering (v0.185+, must use `Timer` not `Clock`)
- `@dimforge/rapier3d-compat` — WASM physics (same engine as Bruno Simon)
- `gsap` — animations (optional)
- `howler` — audio (optional)

## File Structure
```
src/game/
├── Game.js
├── Time.js
├── Inputs.js
├── Rendering.js
├── Player.js
├── Physics/
│   ├── Physics.js
│   └── PhysicsVehicle.js
└── World/
    └── World.js
src/scenes/GameScene.jsx       (React wrapper — mount/destroy)
```

## Build Notes
- Three.js + Rapier3d = ~3.16MB minified, ~1.1MB gzipped
- Vite dev on port 3001
- Proxy `/api` → backend (configure in vite.config.js)

## Decision Log (Why Things Were Built This Way)
1. **Pure Three.js over R3F**: Bruno Simon uses pure Three.js. Gives full control over render loop, physics step, and camera. No reconciler overhead.
2. **Rapier3d over Cannon.js**: Same engine Bruno uses. WASM-based, fast, good vehicle support. However: Rust aliasing is a persistent footgun.
3. **Singleton Game with callbacks**: Clean separation — React owns the DOM, engine owns the 3D. No shared state, just events.
4. **No external car model**: Keeps bundle size smaller and avoids GLTF loading complexity. 20 primitives read as "car" at driving distance.
5. **Invisible walls over infinite world**: Ground is 80×80 with Rapier static collider walls. Keeps physics bounded and prevents cars from falling off.

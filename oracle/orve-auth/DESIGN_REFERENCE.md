# ORVE Auth — Design Reference & Session Memory

> **Think like**: Senior UI/UX developer at a top-tier creative agency (e.g., Active Theory, Ustwo, Instrument).
> **Reference brands**: Podium.global, Stripe, Linear, Bruno Simon, Active Theory.
> **Core belief**: Every pixel tells a story. Animations aren't decoration — they're communication.

---

## Project Location
`/Users/somitkothari/Desktop/ORVE/oracle/orve-auth/`

## Stack
- **React 19** + **Vite 8** (no TypeScript, no Tailwind — plain CSS in `src/index.css`)
- **Framer Motion ^12.42.0** — spring physics, scroll triggers, layout animations
- **react-router-dom ^7.18.1** — `/` (Welcome), `/login` (Login), `/app` (terminal proxy)
- **@react-oauth/google ^0.13.5** — Google Sign-In

## Dev Server
- Port: **3001**
- Proxies: `/api` → `localhost:8000` (FastAPI backend), `/app` → `localhost:3000` (ORVE terminal)
- Start: `npm run dev`, Build: `npm run build`

---

## 1. Design Philosophy

### The Emotional Arc
Every visit to ORVE should feel like walking into a control room.

```
Pre-visit (URL typed)      →   Curiosity
Load (gradient + noise)    →   Anticipation — "Something is loading"
Hero entrance (ORVE falls) →   Impact — "This is serious"
Content scroll             →   Discovery — "This is deep"
CTA                       →   Action — "I want in"
```

### Core Principles
1. **Impact over polish** — Bold, dramatic, memorable. Not "clean" — **powerful**.
2. **Every animation tells a story** — No random animations. The ORVE text falls from above because it's *arriving*. The counters count up because we're *building* a picture. Particles fly outward because the brand *landed*.
3. **Physicality** — Things feel like they have mass, weight, and material. Springs not tweens. Gravity not fades.
4. **Whitespace is content** — Podium uses vast empty space to make their few elements feel monumental. Mimic this.
5. **Dim the lights** — Pure black (`#000`) background. Content is spotlighted. The screen is a stage.

---

## 2. Brand Identity

### Color System
```css
--bg: #000                   /* Pure black — the void */
--ink: #fff                  /* Pure white — truth */
--ink-70: rgba(255,255,255,0.7)  /* Primary body text */
--ink-50: rgba(255,255,255,0.5)  /* Secondary text */
--ink-30: rgba(255,255,255,0.3)  /* Labels, muted */
--ink-15: rgba(255,255,255,0.15) /* Borders hover */
--ink-10: rgba(255,255,255,0.1)  /* Default borders */
--ink-06: rgba(255,255,255,0.06) /* Subtle borders */
--ink-04: rgba(255,255,255,0.04) /* Card bg */
--accent: #fff               /* Accent is white — no color */
```

**Why no accent color?** ORVE is about clarity, not personality. The data is the hero. Pure black/white keeps it surgical.

### Typography
```css
--sans: 'Inter', system-ui, sans-serif;   /* Geometric, clinical */
--mono: 'JetBrains Mono', 'SF Mono', monospace;
html { font-size: 62.5%; }  /* 1rem = 10px */
```
- **All caps everywhere**. Body text uses sentence case only in paragraphs.
- Headlines: 700 weight, `-0.05em` letter-spacing, 0.8 line-height
- Labels: 500 weight, `0.1em` letter-spacing, 1.1-1.2rem
- Mono: used only for numeric counters

### Spacing System
- Base unit: 0.8rem (8px)
- Section padding: `6.4rem 4rem` (desktop), `4rem 2.4rem` (mobile)
- Grid gaps: 1.6rem (tight), 3.2rem (standard), 4.8rem (wide)
- Content max-width: unbounded (full-bleed)

---

## 3. Animation System

### Ease Curves
The **only** easing curve you use:
```js
[0.16, 1, 0.3, 1]  // Custom ease-out-expo
```
Applied as `transition={{ ease: [0.16, 1, 0.3, 1], duration: 0.6 }}`

For spring physics (massive, physical feels):
```js
transition={{ type: 'spring', stiffness: 200, damping: 20, mass: 0.8 }}
```

### Animation Hierarchy
| Layer | What | Duration | Physics |
|-------|------|----------|---------|
| **Tier 0** (Hero entrance) | ORVE brand fall + dust | 1.5-2s | Stiffness 200, damping 18, mass 1.2 |
| **Tier 1** (Hero reveal) | Subtitle, tagline, CTAs | 0.6-1s stagger | Ease-out-expo |
| **Tier 2** (Scroll reveals) | Counters, feature cards, sections | 0.5-0.7s | Ease-out-expo |
| **Tier 3** (Micro-interactions) | Hover glows, cursor tracking | 0.15-0.3s | Spring stiffness 300+ |

### The Hero Sequence (Critical Path)
```
TIME 0.0s    → Page loads. Screen = pure black + MeshGradient + FilmGrain + DotPattern + FloatingShapes
TIME 0.5s    → ORVE text appears at y: -300, scale: 3, rotateX: 15, opacity: 0 (above viewport, huge)
TIME 0.5-1.5s→ ORVE falls with spring physics toward y: 0, scale: 1, rotateX: 0, opacity: 1
               → On impact (y reaches ~0), slight bounce overshoot
TIME 1.5s    → Dust particles BURST from landing point (20-30 particles in random directions)
               → Particles: small white/translucent dots, spring outward, fade over 1-1.5s
TIME 1.8s    → Subtitle "Oracle Research & Valuation Engine" scrambles in
TIME 2.2s    → Tagline paragraph fades in (TextReveal)
TIME 2.6s    → CTA buttons stagger in (MagneticButton appears)
TIME 3.0s    → Number counters begin counting up (scroll-triggered in viewport)
```

### Dust Particle Spec
- **Count**: 20-30 particles (use `useMemo` with fixed random seeds)
- **Shape**: Tiny circles, 2-4px diameter
- **Color**: `rgba(255, 255, 255, 0.6)` fading to `rgba(255, 255, 255, 0)`
- **Trajectory**: Random radial burst from center (x: random ±150px, y: random ±120px)
- **Duration**: 0.8-1.5s, staggered by index
- **Easing**: `easeOut` — particles decelerate as if hitting air resistance
- **Implementation**: `useState('idle'|'landing'|'landed')` state machine

---

## 4. Page Architecture

### `/` — Welcome (Landing)
```
┌──────────────────────────────────────────────┐
│  CustomCursor (fixed, z-index: 9999)          │
│  ScrollProgress (fixed, top-left, z-index:100)│
│  Nav: [Sign in] (fixed, top-right, z-index:100)│
├──────────────────────────────────────────────┤
│  Background Layer (fixed, z-index: 0)          │
│  │  MeshGradient (animated simplex noise)     │
│  │  FloatingShapes (12 geometric + mouse)     │
│  │  DotPattern (SVG dot grid, radial fade)    │
│  │  FilmGrain (canvas noise, overlay)         │
├──────────────────────────────────────────────┤
│  Content Layer (relative, z-index: 1)          │
│                                                │
│  ┌── HERO (100vh) ──────────────────────────┐  │
│  │  ORVE (falls from sky + dust particles)  │  │
│  │  Subtitle (TextScramble)                 │  │
│  │  Tagline                                 │  │
│  │  [Sign in to ORVE] [View demo]           │  │
│  │  5 Valuation  7 Quality  3 Data          │  │
│  │  "Scroll down" indicator                  │  │
│  └──────────────────────────────────────────┘  │
│                                                │
│  ┌── FEATURES ──────────────────────────────┐  │
│  │  "Capabilities" label                     │  │
│  │  ┌─────────┬──────────┬──────────┐      │  │
│  │  │ Methods │ Features │ Data     │      │  │
│  │  │ DCF     │ VEDA     │ NSE      │      │  │
│  │  │ P/E     │ Screening│ BSE      │      │  │
│  │  │ EV/EBIT │ Narrative│ Yahoo Fin│      │  │
│  │  └─────────┴──────────┴──────────┘      │  │
│  └──────────────────────────────────────────┘  │
│                                                │
│  ┌── CTA ───────────────────────────────────┐  │
│  │  "Not the finish line."                   │  │
│  │  "Let's build your research terminal."    │  │
│  │  [Sign in to ORVE] [View demo]           │  │
│  └──────────────────────────────────────────┘  │
│                                                │
│  ┌── FOOTER ────────────────────────────────┐  │
│  │  Disclaimer text           ORVE 2026      │  │
│  └──────────────────────────────────────────┘  │
└──────────────────────────────────────────────┘
```

### `/login` — Login
- Same background layer structure as Welcome
- Centered card (no bg, just content)
- TextScramble "Sign in" header
- Form: email + password (thin underline inputs)
- MagneticButton for submit
- Google OAuth button
- "Forgot password?" toggle
- Nav: [ORVE] link back to home

---

## 5. Component Inventory

### Agent-Built Components (src/components/)

#### `CustomCursor.jsx`
- 6px white dot + 20px white ring
- `mix-blend-mode: difference` (inverts behind it)
- Dot: high-stiffness spring (500), Ring: lower stiffness (200)
- Dot scales 2x on hover, ring scales 3x
- Hidden on touch devices and `prefers-reduced-motion`
- `data-cursor-hover` attribute on elements that should trigger hover state
- Automatically detects `<a>`, `<button>`, and `[data-cursor-hover]` elements

#### `FloatingShapes.jsx`
- 12 geometric shapes (circles, rings, dots, lines)
- Positioned at % positions across viewport
- Each shape drifts on 16-30s animation cycles (y, x, rotate, scale, opacity)
- Mouse parallax: shapes move ±10px based on cursor position via spring
- Fixed positioning at z-index: 1

#### `TiltCard.jsx`
- 3D perspective tilt on hover (maxTilt prop, default 8°)
- Follow-cursor glare overlay (radial gradient)
- 1.02x scale on hover
- Stiffness: 300, damping: 30 spring for rotation smoothing
- `transformPerspective: 1000` for proper 3D

#### `ParallaxSection.jsx`
- Wraps children in scroll-driven translateY
- Uses `useScroll` + `useTransform` + `useSpring`
- `speed` prop: positive = moves with scroll, negative = moves against scroll
- Default: speed 0.5

#### `NumberCounter.jsx`
- Scroll-triggered count-up animation
- Uses `useMotionValue` → `useSpring` → `useTransform` for smooth counting
- Once triggered, counts from 0 to `value` over `duration` seconds
- `prefix`, `suffix`, `decimals`, `label` props
- CSS: 4.8rem bold value, 1.2rem uppercase label below

### Primitives (src/components/Primitives.jsx)

| Component | Purpose | Key Props |
|-----------|---------|-----------|
| `MeshGradient` | Full-screen animated simplex noise canvas | `colors=[string[]]`, `speed=0.0004`, `scale=0.0015` |
| `DotPattern` | SVG dot grid with radial fade | `dotRadius=1`, `spacing=24`, `color`, `radialFade` |
| `FilmGrain` | Canvas noise overlay for analog texture | `intensity=0.06`, `fps=12`, `blendMode="overlay"` |
| `ScrollReveal` | Scroll-triggered entrance animation | `variant`, `delay`, `duration=0.6`, `once` |
| `StaggerReveal` | Stagger multiple children | `staggerDelay=0.1`, `variant` |
| `TextReveal` | Word-by-word reveal with blur | `text`, `delay`, `as` |
| `TextScramble` | Character decode effect | `text`, `trigger="mount"`, `duration=1500` |
| `SpotlightCard` | Cursor-tracking radial glow | `spotlightColor`, `radius=350` |
| `Magnetic` | Cursor-following spring attraction | `strength=0.35`, `radius=200` |
| `MagneticButton` | Pre-wired magnetic + button | `onClick`, `className` |
| `GridPattern` | SVG grid lines (Vercel-style) | `cellSize=40`, `color`, `lineWidth` |

### ScrollReveal Variants
`fade-up`, `fade-down`, `fade-left`, `fade-right`, `zoom-in`, `zoom-out`, `flip-up`, `blur-in`

---

## 6. Background Layer Architecture

The key insight: **background layers must be `position: fixed`** so they cover the viewport regardless of scroll position.

```jsx
{/* Fixed background — spans viewport, never moves */}
<div className="fixed inset-0 w-full h-full" style={{ zIndex: 0, overflow: 'hidden' }}>
  <MeshGradient ... />
  <FloatingShapes />           {/* pointer-events: none */}
  <DotPattern ... />           {/* absolute inset-0 */}
  <FilmGrain ... />            {/* absolute inset-0, pointer-events: none */}
</div>

{/* Content — scrolls normally, sits above background */}
<div style={{ position: 'relative', zIndex: 1 }}>
  ...sections...
</div>
```

**Important**: MeshGradient's canvas uses `getBoundingClientRect()` for sizing. When inside a `fixed inset-0` container, it correctly matches viewport dimensions. The `w-full h-full` class ensures canvas fills the container.

---

## 7. Login Page Design

The login page uses the **exact same background architecture** as Welcome. The form is simple:

```
┌── Background (fixed, same as welcome) ──────┐
│                                               │
│  Nav: [ORVE] (back to home)                   │
│                                               │
│         "Sign in" ← TextScramble              │
│    Oracle Research & Valuation Engine         │
│                                               │
│    Email                                      │
│    ──────────────────────────────────────     │
│                                               │
│    Password                                   │
│    ──────────────────────────────────────     │
│                                               │
│    ╔══════════════════════════════╗           │
│    ║       Sign in               ║ ← Magnetic │
│    ╚══════════════════════════════╝           │
│                                               │
│    ───────────── or ─────────────             │
│                                               │
│    [Google Sign-In button]                    │
│                                               │
│    Forgot password?                           │
│                                               │
└───────────────────────────────────────────────┘
```

**States**: idle → loading → success (redirects to `/app`) / error (shows inline message)

---

## 8. Build & CI

- **Build**: `npm run build` — outputs to `dist/`
- **Lint**: none configured yet (consider adding eslint)
- **Type checking**: none (no TypeScript)
- **Dependencies to never add**: Tailwind, CSS modules, styled-components, Three.js (unless explicitly decided)

---

## 9. Past Mistakes (Don't Repeat)

1. **Thin serif fonts** — No. Bold geometric sans only. Everything uppercase.
2. **Too much text** — Podium uses ~50 words on their hero. Cut copy ruthlessly.
3. **Card backgrounds** — Podium has no cards. Border `rgba(255,255,255,0.06)` is enough.
4. **"Clean" instead of "impactful"** — This is an equity research terminal, not a yoga studio. Be bold.
5. **Background layers not fixed** — MeshGradient was constrained to hero section. Fixed container fixes this.
6. **Motion.div without importing motion** — Always check imports after refactoring.
7. **Inline `<style>` tags** — Move all styles to `index.css` for maintainability.
8. **Event handlers not responding to cursor** — Use `data-cursor-hover` attribute.
9. **Unused npm dependencies** — `lucide-react`, `recharts`, etc. Don't install unless used.

---

## 10. Priority Build Order

### ✅ Done
- MeshGradient (animated simplex noise)
- DotPattern + FilmGrain overlays
- ScrollReveal, StaggerReveal, TextReveal, TextScramble
- SpotlightCard + MagneticButton
- Scroll progress indicator
- Routing + auth
- CustomCursor (6px dot + 20px ring)
- FloatingShapes (12 geometric shapes with mouse parallax)
- TiltCard (3D hover with glare)
- ParallaxSection (scroll-driven translateY)
- NumberCounter (scroll-triggered count-up)
- Background layers fixed to viewport
- Login page redesigned with backgrounds + animations
- Hero sequence: ORVE falls from sky → dust particles → subtitle → tagline → CTAs → counters

### 🔜 Next
- GSAP ScrollTrigger for pin/scrub sections (optional upgrade)
- Lenis smooth scroll (if scroll feel needs to be flawless)
- Loading state with skeleton/preloader

---

## 11. Project Inventory

```
orve-auth/
├── DESIGN_REFERENCE.md                 ← THIS FILE
├── index.html                          ← Google Fonts (Inter + JetBrains Mono)
├── vite.config.js                      ← Port 3001, proxy /api + /app
├── package.json
├── src/
│   ├── main.jsx                        ← Entry: BrowserRouter + GoogleOAuthProvider
│   ├── App.jsx                         ← Routes: / → Welcome, /login → Login, /app → proxied
│   ├── index.css                       ← ALL styles
│   ├── lib/
│   │   └── utils.js                    ← cn() utility
│   ├── components/
│   │   ├── Primitives.jsx              ← All animation primitives
│   │   ├── CustomCursor.jsx            ← 6px dot + 20px ring
│   │   ├── FloatingShapes.jsx          ← 12 geometric shapes
│   │   ├── TiltCard.jsx                ← 3D perspective tilt
│   │   ├── ParallaxSection.jsx         ← Scroll-driven parallax
│   │   └── NumberCounter.jsx           ← Scroll-triggered count-up
│   ├── pages/
│   │   ├── Welcome.jsx                 ← Landing page
│   │   └── Login.jsx                   ← Login page
│   └── hooks/
│       └── useAuth.js                  ← Auth logic
└── dist/                               ← Build output (gitignored)
```

---

## 12. Backlog / Future Ideas

- **GSAP ScrollTrigger** — pin/scrub reveal sections (more dramatic than ScrollReveal)
- **Lenis** — smooth scrolling for premium wheel feel
- **Spline 3D scene** — interactive 3D visualization in hero
- **Audio** — subtle ambient sound on interaction
- **Loading screen** — preloader animation before hero
- **Cookie/visitor counter** — "X analysts researching today"
- **Error boundary** — graceful fallback if auth fails
- **Analytics** — track page views, sign-ins, demo starts
- **Performance audit** — Lighthouse score target: 90+ across all metrics

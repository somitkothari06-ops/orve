/* ==========================================================================
   ORVE DESIGN SYSTEM — Master File
   ==========================================================================
   Encodes 8 design languages from the peachweb brief:
     THE VOID    — negative space, single focal object, cinematic stillness
     BLACK NEURAL — connected nodes, flowing data, organic intelligence
     KINETIC     — mechanical assembly, precision engineering, no fades
     THE STACK   — layered vertical hierarchy, exploded views
     THERMAL     — information as energy, heat gradients, soft glow
     AXIS        — orbital layouts, radial symmetry, central anchor
     SMOOTH AXIS — softened axis, fluid orbit, elegant rotation
     MACHINA     — premium industrial, matte metal, studio lighting

   Every export is reusable across all components.
   ========================================================================== */

import { motion, useMotionValue, useSpring, useTransform, useScroll, useInView } from "motion/react";
import { useRef, useMemo, useCallback, useEffect, useState } from "react";

// ──────────────────────────────────────────────────────────────────────────────
// ENGINE — Spring & Easing Configurations
// ──────────────────────────────────────────────────────────────────────────────

/** Physical mass-spring-damper configs — everything feels like it has weight */
export const SPRING = {
  machina: { type: "spring", stiffness: 280, damping: 36, mass: 1.4 },    // heavy industrial
  kinetic: { type: "spring", stiffness: 420, damping: 28, mass: 0.8 },    // snappy mechanical
  void: { type: "spring", stiffness: 120, damping: 24, mass: 1.8 },       // slow floating
  neural: { type: "spring", stiffness: 160, damping: 20, mass: 1.0 },     // organic breathing
  axis: { type: "spring", stiffness: 340, damping: 32, mass: 1.2 },       // balanced orbit
  thermal: { type: "spring", stiffness: 60, damping: 16, mass: 2.0 },     // slow energy flow
  glass: { type: "spring", stiffness: 300, damping: 30, mass: 0.6 },      // responsive tilt
  precision: { type: "spring", stiffness: 600, damping: 48, mass: 0.4 },  // ultra-precise
};

/** Cubic-bezier easing curves */
export const EASE = {
  machina: [0.16, 1, 0.3, 1],
  kinetic: [0.34, 1.56, 0.64, 1],
  void: [0.6, 0, 0.4, 1],
  neural: [0.4, 0, 0.2, 1],
  axis: [0.2, 0, 0.2, 1],
  smooth: [0.45, 0, 0.1, 1],
  thermal: [0.6, 0, 0.6, 1],
  out: [0, 0, 0.2, 1],
  in: [0.4, 0, 1, 1],
};

// ──────────────────────────────────────────────────────────────────────────────
// MASONRY — Spatial System
// ──────────────────────────────────────────────────────────────────────────────

export const SPACE = {
  /** THE VOID spacing — generous negative space */
  void: { gap: 16, padding: { section: "clamp(48px, 8vw, 120px)", card: 20 } },
  /** MACHINA spacing — precise, consistent */
  machina: { gap: 12, padding: { section: "clamp(32px, 4vw, 64px)", card: 16 } },
  /** Depth layers for parallax / THE STACK */
  depth: { near: 1.2, mid: 1.0, far: 0.6, deep: 0.3 },
  /** Z-index layers */
  z: { bg: 0, surface: 1, card: 10, overlay: 100, modal: 1000, cursor: 9999 },
};

// ──────────────────────────────────────────────────────────────────────────────
// LIGHTING — Studio & Atmospheric
// ──────────────────────────────────────────────────────────────────────────────

export const LIGHT = {
  /** MACHINA studio lighting gradients */
  studio: "radial-gradient(ellipse 80% 50% at 50% -20%, rgba(255,255,255,0.06) 0%, transparent 70%)",
  rim: "linear-gradient(180deg, rgba(255,255,255,0.03) 0%, transparent 40%)",
  /** THERMAL energy glow */
  thermal: (intensity = 0.15) => `radial-gradient(ellipse 60% 40% at 50% 100%, rgba(232,178,88,${intensity}) 0%, transparent 70%)`,
  /** THE VOID atmospheric fog */
  fog: (depth = 0.3) => `radial-gradient(ellipse at 50% 50%, rgba(255,255,255,${depth * 0.02}) 0%, transparent 60%)`,
  /** BLACK NEURAL node glow */
  node: (color = "255,255,255", intensity = 0.08) => `radial-gradient(circle at center, rgba(${color},${intensity}) 0%, transparent 60%)`,
  /** Spotlight following cursor */
  spotlight: (x = 0.5, y = 0.5) => `radial-gradient(circle 400px at ${x * 100}% ${y * 100}%, rgba(255,255,255,0.03) 0%, transparent 100%)`,
};

// ──────────────────────────────────────────────────────────────────────────────
// MATERIAL — Surface Definitions
// ──────────────────────────────────────────────────────────────────────────────

export const MATERIAL = {
  /** MACHINA — matte metal with brushed texture */
  machina: {
    background: "var(--panel)",
    border: "1px solid var(--line)",
    boxShadow: "0 1px 2px rgba(0,0,0,0.3), inset 0 1px 0 rgba(255,255,255,0.03)",
    borderRadius: "var(--radius)",
  },
  /** MACHINA — brushed aluminum card */
  brushed: {
    background: "var(--panel-2)",
    border: "1px solid var(--line-strong)",
    boxShadow: "0 2px 4px rgba(0,0,0,0.3), inset 0 1px 0 rgba(255,255,255,0.04)",
    borderRadius: "var(--radius)",
  },
  /** Glass — frosted with backdrop blur */
  glass: {
    background: "var(--glass-fill)",
    border: "1px solid var(--glass-border)",
    backdropFilter: "blur(24px)",
    WebkitBackdropFilter: "blur(24px)",
    borderRadius: "var(--radius)",
  },
  /** Deep surface for backgrounds */
  deep: {
    background: "var(--bg-deep)",
    border: "1px solid var(--line-soft)",
    borderRadius: "var(--radius)",
  },
  /** Elevated — for modals/dialogs */
  elevated: {
    background: "var(--bg-elev)",
    border: "1px solid var(--line-strong)",
    boxShadow: "0 8px 32px rgba(0,0,0,0.5)",
    borderRadius: "var(--radius)",
  },
};

// ──────────────────────────────────────────────────────────────────────────────
// TRANSITIONS — Page, Element, Text, Stagger
// ──────────────────────────────────────────────────────────────────────────────

/** Page transitions — AnimatePresence variants */
export const PAGE_VARIANTS = {
  /** THE VOID — fade up with depth */
  void: {
    initial: { opacity: 0, y: 12, scale: 0.98 },
    animate: { opacity: 1, y: 0, scale: 1 },
    exit: { opacity: 0, y: -8, scale: 0.98 },
    transition: { duration: 0.4, ease: EASE.machina },
  },
  /** MACHINA — precision slide */
  machina: {
    initial: { opacity: 0, x: -8, clipPath: "inset(0 100% 0 0)" },
    animate: { opacity: 1, x: 0, clipPath: "inset(0 0% 0 0)" },
    exit: { opacity: 0, x: 8, clipPath: "inset(0 0% 0 100%)" },
    transition: { duration: 0.35, ease: EASE.machina },
  },
  /** KINETIC — assemble from parts */
  kinetic: {
    initial: { opacity: 0, scale: 0.92, y: 20 },
    animate: { opacity: 1, scale: 1, y: 0 },
    exit: { opacity: 0, scale: 0.92, y: -20 },
    transition: { type: "spring", stiffness: 400, damping: 30, mass: 0.8 },
  },
  /** SMOOTH AXIS — rotate in from center */
  axis: {
    initial: { opacity: 0, rotateX: -8, y: 20, perspective: 1000 },
    animate: { opacity: 1, rotateX: 0, y: 0, perspective: 1000 },
    exit: { opacity: 0, rotateX: 8, y: -20, perspective: 1000 },
    transition: { duration: 0.5, ease: EASE.smooth },
  },
  /** THE STACK — layers peel apart */
  stack: {
    initial: { opacity: 0, y: 40, scaleY: 0.92, transformOrigin: "top" },
    animate: { opacity: 1, y: 0, scaleY: 1, transformOrigin: "top" },
    exit: { opacity: 0, y: -20, scaleY: 0.95, transformOrigin: "bottom" },
    transition: { duration: 0.4, ease: EASE.out },
  },
};

export function PageTransition({ children, mode = "void", ...props }) {
  return (
    <motion.div variants={PAGE_VARIANTS[mode]} initial="initial" animate="animate" exit="exit" {...props}>
      {children}
    </motion.div>
  );
}

/** Stagger children entrance */
export function StaggerSet({ children, stagger = 0.05, mode = "void", ...props }) {
  return (
    <motion.div
      initial="hidden" animate="visible"
      variants={{ hidden: {}, visible: { transition: { staggerChildren: stagger, delayChildren: 0.1 } } }}
      {...props}
    >
      {children}
    </motion.div>
  );
}

export function StaggerItem({ children, direction = "y", offset = 16, ...props }) {
  const axis = direction === "y" ? { y: offset } : { x: offset };
  return (
    <motion.div
      variants={{
        hidden: { opacity: 0, ...axis, scale: 0.98 },
        visible: { opacity: 1, ...axis, scale: 1, transition: { ease: EASE.machina, duration: 0.4 } },
      }}
      {...props}
    >
      {children}
    </motion.div>
  );
}

/** Text reveal — word by word slide-up */
export function TextReveal({ text, as: Tag = "p", ...props }) {
  const ref = useRef(null);
  const inView = useInView(ref, { once: true, margin: "-40px" });
  const words = useMemo(() => text.split(" "), [text]);
  return (
    <Tag ref={ref} style={{ overflow: "hidden", display: "flex", flexWrap: "wrap", gap: "0.2em" }} {...props}>
      {words.map((w, i) => (
        <motion.span
          key={i}
          initial={{ opacity: 0, y: 20, rotateX: 12 }}
          animate={inView ? { opacity: 1, y: 0, rotateX: 0 } : {}}
          transition={{ delay: i * 0.04, duration: 0.5, ease: EASE.machina }}
          style={{ display: "inline-block", perspective: 600 }}
        >
          {w}
        </motion.span>
      ))}
    </Tag>
  );
}

// ──────────────────────────────────────────────────────────────────────────────
// KINETIC — Mechanical assembly primitives
// ──────────────────────────────────────────────────────────────────────────────

/** Rotating joint — for gears, dials, orbital elements */
export function RotatingJoint({ children, speed = 1, ...props }) {
  return (
    <motion.div
      animate={{ rotate: 360 }}
      transition={{ repeat: Infinity, duration: 20 / speed, ease: "linear" }}
      {...props}
    >
      {children}
    </motion.div>
  );
}

/** Sliding panel — slides in/out on mount */
export function SlidePanel({ children, from = "left", delay = 0, ...props }) {
  const fromMap = { left: { x: -40 }, right: { x: 40 }, top: { y: -40 }, bottom: { y: 40 } };
  return (
    <motion.div
      initial={{ opacity: 0, ...fromMap[from] }}
      animate={{ opacity: 1, x: 0, y: 0 }}
      transition={{ delay, type: "spring", stiffness: 300, damping: 28, mass: 1.2 }}
      {...props}
    >
      {children}
    </motion.div>
  );
}

/** Pivot fold — unfolds like a hinge */
export function PivotReveal({ children, delay = 0, ...props }) {
  return (
    <motion.div
      initial={{ rotateX: 90, opacity: 0, transformOrigin: "top" }}
      animate={{ rotateX: 0, opacity: 1 }}
      transition={{ delay, type: "spring", stiffness: 200, damping: 24, mass: 1.4 }}
      style={{ perspective: 800 }}
      {...props}
    >
      {children}
    </motion.div>
  );
}

/** Lock indicator — snaps into place with a brief scale bounce */
export function LockSpring({ children, delay = 0, ...props }) {
  return (
    <motion.div
      initial={{ scale: 0.6, opacity: 0 }}
      animate={{ scale: 1, opacity: 1 }}
      transition={{ delay, type: "spring", stiffness: 500, damping: 16, mass: 0.4 }}
      {...props}
    >
      {children}
    </motion.div>
  );
}

// ──────────────────────────────────────────────────────────────────────────────
// THERMAL — Energy visualization primitives
// ──────────────────────────────────────────────────────────────────────────────

/** Heat map gradient generator */
export function heatGradient(value, min = 0, max = 100) {
  const t = Math.max(0, Math.min(1, (value - min) / (max - min)));
  const r = Math.round(255 * t);
  const g = Math.round(255 * (1 - t));
  return `rgba(${r}, ${g}, 80, ${0.15 + 0.4 * t})`;
}

/** Pulsing energy glow */
export function EnergyPulse({ children, color = "var(--up)", ...props }) {
  return (
    <motion.div
      animate={{ boxShadow: [`0 0 6px ${color}20`, `0 0 18px ${color}50`, `0 0 6px ${color}20`] }}
      transition={{ repeat: Infinity, duration: 3, ease: "easeInOut" }}
      {...props}
    >
      {children}
    </motion.div>
  );
}

/** Flowing gradient background — thermal shift */
export function ThermalGradient({ children, hue1 = "0", hue2 = "220", speed = 1, ...props }) {
  return (
    <motion.div
      animate={{ background: [`linear-gradient(135deg, hsl(${hue1}, 10%, 8%) 0%, hsl(${hue2}, 5%, 4%) 100%)`,
        `linear-gradient(135deg, hsl(${+hue2}, 10%, 8%) 0%, hsl(${hue1}, 5%, 4%) 100%)`,
        `linear-gradient(135deg, hsl(${hue1}, 10%, 8%) 0%, hsl(${hue2}, 5%, 4%) 100%)`] }}
      transition={{ repeat: Infinity, duration: 8 / speed, ease: "easeInOut" }}
      {...props}
    >
      {children}
    </motion.div>
  );
}

// ──────────────────────────────────────────────────────────────────────────────
// AXIS — Orbital & Radial Layout
// ──────────────────────────────────────────────────────────────────────────────

/** Orbit wrapper — children orbit around center */
export function Orbit({ children, radius = 80, speed = 1, delay = 0, ...props }) {
  return (
    <motion.div
      initial={{ rotate: delay * 360 }}
      animate={{ rotate: 360 }}
      transition={{ repeat: Infinity, duration: 12 / speed, ease: "linear" }}
      style={{ position: "absolute", width: radius * 2, height: radius * 2, top: "50%", left: "50%", marginTop: -radius, marginLeft: -radius }}
      {...props}
    >
      <div style={{ position: "absolute", top: 0, left: "50%", transform: "translateX(-50%)" }}>
        {children}
      </div>
    </motion.div>
  );
}

/** Radial menu items — evenly spaced around circle */
export function RadialMenu({ items, radius = 120, ...props }) {
  return (
    <div style={{ position: "relative", width: radius * 2 + 80, height: radius * 2 + 80 }} {...props}>
      <div style={{ position: "absolute", top: "50%", left: "50%", transform: "translate(-50%, -50%)", zIndex: 2 }}>
        {items.center}
      </div>
      {items.orbitals?.map((item, i) => {
        const angle = (i / items.orbitals.length) * 360;
        const rad = (angle * Math.PI) / 180;
        const x = radius * Math.cos(rad);
        const y = radius * Math.sin(rad);
        return (
          <motion.div
            key={i}
            initial={{ opacity: 0, scale: 0 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ delay: 0.2 + i * 0.08, type: "spring", stiffness: 200, damping: 20 }}
            style={{ position: "absolute", top: "50%", left: "50%", transform: `translate(calc(-50% + ${x}px), calc(-50% + ${y}px))`, zIndex: 1 }}
          >
            {item}
          </motion.div>
        );
      })}
    </div>
  );
}

// ──────────────────────────────────────────────────────────────────────────────
// THE STACK — Layered depth & exploded views
// ──────────────────────────────────────────────────────────────────────────────

/** Exploded layer — each child separated by Z offset */
export function ExplodedStack({ children, offset = 8, gap = 4, ...props }) {
  const items = Array.isArray(children) ? children : [children];
  return (
    <div style={{ position: "relative", perspective: 600 }} {...props}>
      {items.map((child, i) => (
        <motion.div
          key={i}
          initial={{ y: 0, z: 0 }}
          whileHover={{ y: -offset * i, z: offset * i, transition: { type: "spring", stiffness: 200, damping: 20 } }}
          style={{ position: i > 0 ? "absolute" : "relative", top: i > 0 ? gap * i : 0, left: i > 0 ? gap * i : 0,
            width: i > 0 ? `calc(100% - ${gap * i * 2}px)` : "100%", zIndex: items.length - i,
            transition: "transform 0.3s ease", transformStyle: "preserve-3d" }}
        >
          {child}
        </motion.div>
      ))}
    </div>
  );
}

/** Depth card — parallax-responsive card layers */
export function DepthCard({ layers, className, ...props }) {
  const ref = useRef(null);
  const { scrollYProgress } = useScroll({ target: ref, offset: ["start end", "end start"] });
  return (
    <div ref={ref} className={className} style={{ position: "relative", overflow: "hidden" }} {...props}>
      {layers.map((layer, i) => {
        const depth = [1.2, 1.0, 0.8, 0.6][i] ?? 0.5;
        return (
          <motion.div
            key={i}
            style={{ position: i === 0 ? "relative" : "absolute", inset: 0, zIndex: layers.length - i }}
            animate={{ y: 0 }}
          >
            {typeof layer === "function" ? layer(scrollYProgress, depth) : layer}
          </motion.div>
        );
      })}
    </div>
  );
}

// ──────────────────────────────────────────────────────────────────────────────
// THE VOID — Negative space & focal isolation
// ──────────────────────────────────────────────────────────────────────────────

/** Hero section with vast negative space */
export function VoidHero({ children, height = "clamp(400px, 60vh, 700px)", ...props }) {
  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 1.2, ease: EASE.void }}
      style={{ minHeight: height, display: "flex", alignItems: "center", justifyContent: "center",
        position: "relative", overflow: "hidden" }}
      {...props}
    >
      <div style={{ position: "absolute", inset: 0, background: LIGHT.fog(0.5), pointerEvents: "none" }} />
      {children}
    </motion.div>
  );
}

/** Cinematic slow-drift element */
export function Float({ children, amplitude = 12, speed = 1, delay = 0, ...props }) {
  return (
    <motion.div
      animate={{ y: [-amplitude, amplitude, -amplitude] }}
      transition={{ repeat: Infinity, duration: 6 / speed, ease: "easeInOut", delay }}
      {...props}
    >
      {children}
    </motion.div>
  );
}

/** Drift across screen — very slow horizontal movement */
export function Drift({ children, distance = 8, speed = 1, ...props }) {
  return (
    <motion.div
      animate={{ x: [-distance, distance, -distance] }}
      transition={{ repeat: Infinity, duration: 10 / speed, ease: "easeInOut" }}
      style={{ display: "inline-block" }}
      {...props}
    >
      {children}
    </motion.div>
  );
}

// ──────────────────────────────────────────────────────────────────────────────
// MACHINA — Industrial precision elements
// ──────────────────────────────────────────────────────────────────────────────

/** Brushed metal panel with rim lighting */
export function MachinaPanel({ children, elevated = false, ...props }) {
  return (
    <div
      style={{
        ...(elevated ? MATERIAL.brushed : MATERIAL.machina),
        position: "relative",
      }}
      {...props}
    >
      <div style={{ position: "absolute", inset: 0, borderRadius: "inherit", background: LIGHT.rim, pointerEvents: "none" }} />
      <div style={{ position: "absolute", inset: 0, borderRadius: "inherit", background: LIGHT.studio, pointerEvents: "none" }} />
      {children}
    </div>
  );
}

/** Industrial corner bracket decoration */
export function CornerBracket({ size = 16, color = "var(--line-strong)", ...props }) {
  return (
    <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} style={{ position: "absolute", ...props.style }} {...props}>
      <path d={`M0 ${size} L0 0 L${size} 0`} fill="none" stroke={color} strokeWidth="1" />
    </svg>
  );
}

/** Precision ruler — horizontal measurement line */
export function RulerLine({ length = "100%", ...props }) {
  return (
    <svg width={length} height="8" style={{ overflow: "visible" }} {...props}>
      <line x1="0" y1="4" x2="100%" y2="4" stroke="var(--line)" strokeWidth="0.5" />
      {[0, 25, 50, 75, 100].map(pct => (
        <line key={pct} x1={`${pct}%`} y1="0" x2={`${pct}%`} y2="8" stroke="var(--line)" strokeWidth="0.5" />
      ))}
    </svg>
  );
}

// ──────────────────────────────────────────────────────────────────────────────
// BLACK NEURAL — Connected node system
// ──────────────────────────────────────────────────────────────────────────────

/** Neural connection line */
export function NeuralLink({ x1, y1, x2, y2, active = false, ...props }) {
  return (
    <motion.line
      x1={x1} y1={y1} x2={x2} y2={y2}
      stroke={active ? "var(--accent)" : "var(--line)"}
      strokeWidth={active ? 1.5 : 0.5}
      initial={{ pathLength: 0, opacity: 0 }}
      animate={{ pathLength: 1, opacity: active ? 0.6 : 0.15 }}
      transition={{ duration: 2, ease: "easeInOut" }}
      {...props}
    />
  );
}

/** Pulsing node dot */
export function NodeDot({ size = 4, color = "var(--ink)", pulse = false, ...props }) {
  return (
    <motion.circle
      r={size / 2}
      fill={color}
      animate={pulse ? { r: [size / 2, size / 2 + 1, size / 2], opacity: [0.4, 0.8, 0.4] } : {}}
      transition={{ repeat: Infinity, duration: 2, ease: "easeInOut" }}
      {...props}
    />
  );
}

// ──────────────────────────────────────────────────────────────────────────────
// COMPOSITE — 3D Tilt Glass Card (combines MACHINA + KINETIC + GLASS)
// ──────────────────────────────────────────────────────────────────────────────

export function TiltCard({ children, className = "", intensity = 10, glare = true, ...props }) {
  const ref = useRef(null);
  const [tilt, setTilt] = useState({ x: 0, y: 0 });
  const [hover, setHover] = useState(false);
  const mouseX = useMotionValue(0.5);
  const mouseY = useMotionValue(0.5);
  const springX = useSpring(mouseX, SPRING.glass);
  const springY = useSpring(mouseY, SPRING.glass);

  const handleMove = useCallback((e) => {
    const rect = ref.current?.getBoundingClientRect();
    if (!rect) return;
    const x = (e.clientX - rect.left) / rect.width;
    const y = (e.clientY - rect.top) / rect.height;
    mouseX.set(x);
    mouseY.set(y);
    setTilt({ x: (y - 0.5) * intensity, y: (0.5 - x) * intensity });
  }, [intensity, mouseX, mouseY]);

  const glareX = useTransform(springX, [0, 1], [0, 100]);
  const glareY = useTransform(springY, [0, 1], [0, 100]);
  const glareBg = useTransform(glareX, glareY, (x, y) =>
    `radial-gradient(circle at ${x}% ${y}%, rgba(255,255,255,0.06) 0%, transparent 50%)`);

  return (
    <motion.div
      ref={ref}
      onMouseMove={handleMove}
      onMouseEnter={() => setHover(true)}
      onMouseLeave={() => { setHover(false); mouseX.set(0.5); mouseY.set(0.5); setTilt({ x: 0, y: 0 }); }}
      animate={{ rotateX: tilt.x, rotateY: tilt.y }}
      transition={{ type: "spring", stiffness: 300, damping: 30, mass: 0.6 }}
      style={{
        ...MATERIAL.glass,
        transformStyle: "preserve-3d",
        perspective: 800,
        position: "relative",
        cursor: "default",
        willChange: "transform",
      }}
      className={className}
      {...props}
    >
      {glare && (
        <motion.div
          style={{
            position: "absolute", inset: 0, borderRadius: "inherit", pointerEvents: "none",
            background: glareBg,
            zIndex: 1,
          }}
        />
      )}
      <div style={{ position: "relative", zIndex: 2, transformStyle: "preserve-3d" }}>
        {children}
      </div>
    </motion.div>
  );
}

// ──────────────────────────────────────────────────────────────────────────────
// HOOKS
// ──────────────────────────────────────────────────────────────────────────────

/** Track scroll depth for parallax */
export function useScrollDepth() {
  const { scrollYProgress } = useScroll();
  return scrollYProgress;
}

/** Animated counter with spring physics */
export function AnimatedValue({ value, prefix = "", suffix = "", decimals = 0, ...props }) {
  const ref = useRef(null);
  const inView = useInView(ref, { once: true });
  const raw = useMotionValue(0);
  const spring = useSpring(raw, { stiffness: 80, damping: 20, mass: 1 });
  const display = useTransform(spring, (v) => `${prefix}${v.toFixed(decimals)}${suffix}`);

  useEffect(() => { if (inView) raw.set(value); }, [inView, value, raw]);

  return <motion.span ref={ref} {...props}>{display}</motion.span>;
}

/** Sequential reveal — for terminal feed / log entries */
export function useTerminalFeed(items, interval = 2000) {
  const [visible, setVisible] = useState([]);
  useEffect(() => {
    if (!items?.length) return;
    let i = 0;
    setVisible([]);
    const timer = setInterval(() => {
      if (i < items.length) {
        setVisible(prev => [...prev, { ...items[i], index: i }]);
        i++;
      } else { clearInterval(timer); }
    }, interval);
    return () => clearInterval(timer);
  }, [items, interval]);
  return visible;
}

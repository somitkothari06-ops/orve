import { useRef, useState, useCallback } from "react";
import { motion, useMotionValue, useSpring, useTransform } from "motion/react";

function useTilt(intensity = 6) {
  const ref = useRef(null);
  const [hover, setHover] = useState(false);
  const mouseX = useMotionValue(0.5);
  const mouseY = useMotionValue(0.5);

  const springX = useSpring(mouseX, { stiffness: 300, damping: 30, mass: 0.6 });
  const springY = useSpring(mouseY, { stiffness: 300, damping: 30, mass: 0.6 });

  const rotateX = useTransform(springY, [0, 1], [intensity, -intensity]);
  const rotateY = useTransform(springX, [0, 1], [-intensity, intensity]);
  const glareX = useTransform(springX, [0, 1], [0, 100]);
  const glareY = useTransform(springY, [0, 1], [0, 100]);

  const handleMove = useCallback((e) => {
    const rect = ref.current?.getBoundingClientRect();
    if (!rect) return;
    mouseX.set((e.clientX - rect.left) / rect.width);
    mouseY.set((e.clientY - rect.top) / rect.height);
  }, [mouseX, mouseY]);

  const handleLeave = useCallback(() => {
    mouseX.set(0.5); mouseY.set(0.5); setHover(false);
  }, [mouseX, mouseY]);

  const handleEnter = useCallback(() => setHover(true), []);

  return { ref, hover, handleMove, handleLeave, handleEnter, rotateX, rotateY, glareX, glareY };
}

export function GlassCard({
  children, className = "", style = {}, tiltAmount = 6, glareOpacity = 0.05,
  interactive = false, mode = "glass", ...props
}) {
  const tilt = useTilt(tiltAmount);

  const surfaces = {
    glass: { background: "var(--card-bg)", border: "1px solid var(--line)", backdropFilter: "blur(16px) saturate(1.1)", boxShadow: "0 2px 8px rgba(0,0,0,0.03)" },
    machina: { background: "var(--panel)", border: "1px solid var(--line)", boxShadow: "0 1px 2px rgba(0,0,0,0.3), inset 0 1px 0 rgba(255,255,255,0.03)" },
    brushed: { background: "var(--panel-2)", border: "1px solid var(--line-strong)", boxShadow: "0 2px 4px rgba(0,0,0,0.3), inset 0 1px 0 rgba(255,255,255,0.04)" },
    deep: { background: "var(--bg-deep)", border: "1px solid var(--line-soft)" },
  };

  const surface = surfaces[mode] || surfaces.glass;
  const isHover = interactive ? tilt.hover : false;

  const glareBg = useTransform(tilt.glareX, tilt.glareY, (x, y) =>
    `radial-gradient(circle at ${x}% ${y}%, rgba(255,255,255,${glareOpacity}) 0%, transparent 55%)`);

  return (
    <motion.div
      ref={interactive ? tilt.ref : undefined}
      className={className}
      onMouseMove={interactive ? tilt.handleMove : undefined}
      onMouseEnter={interactive ? tilt.handleEnter : undefined}
      onMouseLeave={interactive ? tilt.handleLeave : undefined}
      style={{
        position: "relative", overflow: "hidden", borderRadius: "var(--radius)",
        transformStyle: "preserve-3d", perspective: 1000,
        rotateX: interactive ? tilt.rotateX : 0,
        rotateY: interactive ? tilt.rotateY : 0,
        transition: "box-shadow 0.25s ease, border-color 0.25s ease",
        boxShadow: isHover ? "0 8px 32px rgba(0,0,0,0.06), 0 2px 8px rgba(0,0,0,0.03)" : surface.boxShadow,
        ...surface, ...style,
      }}
      {...props}
    >
      {mode === "machina" || mode === "brushed" ? (
        <>
          <div style={{ position: "absolute", inset: 0, borderRadius: "inherit", background: "linear-gradient(180deg, rgba(255,255,255,0.03) 0%, transparent 40%)", pointerEvents: "none", zIndex: 1 }} />
          <div style={{ position: "absolute", inset: 0, borderRadius: "inherit", background: "radial-gradient(ellipse 80% 50% at 50% -20%, rgba(255,255,255,0.06) 0%, transparent 70%)", pointerEvents: "none", zIndex: 1 }} />
        </>
      ) : null}

      <div style={{ position: "relative", zIndex: 2, transformStyle: "preserve-3d" }}>
        {children}
      </div>

      <motion.div
        style={{
          position: "absolute", inset: 0, pointerEvents: "none", zIndex: 3,
          background: glareBg,
          opacity: isHover ? 1 : 0, transition: "opacity 0.3s ease",
        }}
      />
    </motion.div>
  );
}

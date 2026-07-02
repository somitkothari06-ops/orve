import { useEffect, useRef, useState } from "react";
import { motion, useSpring, useMotionValue } from "motion/react";

/**
 * CustomCursor — a small dot that expands and magnetizes to interactive elements.
 * Hides the default cursor. Only active on non-touch devices.
 * Follows with spring physics for a liquid feel.
 * Monochrome: ink/silver instead of amber.
 */
export function CustomCursor() {
  const [visible, setVisible] = useState(false);
  const [hovering, setHovering] = useState(false);
  const cursorRef = useRef(null);

  const x = useMotionValue(-100);
  const y = useMotionValue(-100);
  const springX = useSpring(x, { stiffness: 500, damping: 28 });
  const springY = useSpring(y, { stiffness: 500, damping: 28 });

  useEffect(() => {
    // Don't show on touch devices
    if ("ontouchstart" in window) return;

    function onMove(e) {
      x.set(e.clientX);
      y.set(e.clientY);
      if (!visible) setVisible(true);
    }

    function onEnter() {
      setVisible(true);
    }
    function onLeave() {
      setVisible(false);
    }

    function onOver(e) {
      const target = e.target.closest("button, a, input, textarea, [data-cursor-hover], [role='button'], [role='option']");
      if (target) setHovering(true);
    }
    function onOut(e) {
      const target = e.target.closest("button, a, input, textarea, [data-cursor-hover], [role='button'], [role='option']");
      if (target) setHovering(false);
    }

    document.addEventListener("mousemove", onMove);
    document.addEventListener("mouseenter", onEnter);
    document.addEventListener("mouseleave", onLeave);
    document.addEventListener("mouseover", onOver);
    document.addEventListener("mouseout", onOut);

    return () => {
      document.removeEventListener("mousemove", onMove);
      document.removeEventListener("mouseenter", onEnter);
      document.removeEventListener("mouseleave", onLeave);
      document.removeEventListener("mouseover", onOver);
      document.removeEventListener("mouseout", onOut);
    };
  }, [x, y, visible]);

  if (!visible) return null;

  return (
    <>
      <style>{`
        * { cursor: none !important; }
        @media (pointer: coarse) {
          * { cursor: auto !important; }
        }
      `}</style>
      <motion.div
        ref={cursorRef}
        style={{
          position: "fixed",
          top: 0,
          left: 0,
          x: springX,
          y: springY,
          translateX: "-50%",
          translateY: "-50%",
          width: hovering ? 44 : 8,
          height: hovering ? 44 : 8,
          borderRadius: "50%",
          background: hovering ? "transparent" : "var(--ink)",
          border: hovering ? "1.5px solid var(--ink-4)" : "none",
          boxShadow: hovering
            ? "0 0 20px var(--silver-glow), inset 0 0 10px var(--accent-dim)"
            : "0 0 10px rgba(0,0,0,0.2)",
          pointerEvents: "none",
          zIndex: 99999,
          mixBlendMode: "difference",
          transition: "width 0.25s ease, height 0.25s ease, background 0.25s ease, border 0.25s ease",
        }}
      />
    </>
  );
}

import { useEffect, useRef, useState } from "react";
import { useScroll, useTransform, useSpring, motion } from "motion/react";

/**
 * ParallaxContainer — wraps content and applies scroll-based parallax
 * to child layers at different speeds.
 *
 * Inspired by awwards-level parallax: multiple depth layers, smooth
 * spring physics, GPU-accelerated transforms only.
 *
 * Usage: wrap your section in ParallaxContainer and use ParallaxLayer
 * for elements that should move at different speeds.
 */

export function ParallaxContainer({ children, className = "", style = {} }) {
  const ref = useRef(null);
  const { scrollYProgress } = useScroll({
    target: ref,
    offset: ["start end", "end start"],
  });

  return (
    <div
      ref={ref}
      className={className}
      style={{ position: "relative", overflow: "hidden", ...style }}
    >
      {children}
    </div>
  );
}

/**
 * ParallaxLayer — an element that moves at a specific speed relative to scroll.
 * speed: 0 = fixed (no movement), 1 = normal scroll, 2 = moves 2x faster, -0.5 = moves backward
 */
export function ParallaxLayer({
  children,
  speed = 0.5,
  className = "",
  style = {},
  direction = "vertical", // "vertical" or "horizontal"
}) {
  const ref = useRef(null);
  const { scrollYProgress } = useScroll({
    target: ref,
    offset: ["start end", "end start"],
  });

  const yRange = direction === "vertical" ? [100 * speed, -100 * speed] : [0, 0];
  const xRange = direction === "horizontal" ? [100 * speed, -100 * speed] : [0, 0];

  const rawY = useTransform(scrollYProgress, [0, 1], yRange);
  const rawX = useTransform(scrollYProgress, [0, 1], xRange);

  const y = useSpring(rawY, { stiffness: 60, damping: 20 });
  const x = useSpring(rawX, { stiffness: 60, damping: 20 });

  return (
    <motion.div
      ref={ref}
      className={className}
      style={{
        position: "relative",
        willChange: "transform",
        y: direction === "vertical" ? y : 0,
        x: direction === "horizontal" ? x : 0,
        ...style,
      }}
    >
      {children}
    </motion.div>
  );
}

/**
 * ParallaxHeader — the header background elements move at different parallax speeds.
 * The shader moves slowly, the grid moves medium, the particles move slightly faster.
 */
export function ParallaxHeader({ children }) {
  const ref = useRef(null);
  const { scrollY } = useScroll();

  const shaderY = useTransform(scrollY, [0, 500], [0, 80]);
  const gridY = useTransform(scrollY, [0, 500], [0, 120]);
  const particlesY = useTransform(scrollY, [0, 500], [0, 40]);

  const shaderSpring = useSpring(shaderY, { stiffness: 40, damping: 20 });
  const gridSpring = useSpring(gridY, { stiffness: 40, damping: 20 });
  const particlesSpring = useSpring(particlesY, { stiffness: 40, damping: 20 });

  return (
    <div ref={ref} style={{ position: "relative" }}>
      {children}
    </div>
  );
}

/**
 * ParallaxCard — a card that subtly shifts based on its position in the viewport.
 * Creates a "depth" effect where cards at different scroll positions feel layered.
 */
export function ParallaxCard({ children, speed = 0.15, className = "", style = {} }) {
  const ref = useRef(null);
  const { scrollYProgress } = useScroll({
    target: ref,
    offset: ["start end", "end start"],
  });

  const y = useTransform(scrollYProgress, [0, 1], [60 * speed, -60 * speed]);
  const opacity = useTransform(scrollYProgress, [0, 0.15, 0.85, 1], [0, 1, 1, 0]);
  const scale = useTransform(scrollYProgress, [0, 0.2, 0.8, 1], [0.96, 1, 1, 0.96]);

  const springY = useSpring(y, { stiffness: 50, damping: 20 });
  const springOpacity = useSpring(opacity, { stiffness: 50, damping: 20 });
  const springScale = useSpring(scale, { stiffness: 50, damping: 20 });

  return (
    <motion.div
      ref={ref}
      className={className}
      style={{
        position: "relative",
        willChange: "transform, opacity",
        y: springY,
        opacity: springOpacity,
        scale: springScale,
        ...style,
      }}
    >
      {children}
    </motion.div>
  );
}

/**
 * useScrollDepth — returns a normalized scroll depth (0 to 1) for the current
 * section. Useful for driving custom scroll-linked effects.
 */
export function useScrollDepth(ref) {
  const [depth, setDepth] = useState(0);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;

    function update() {
      const rect = el.getBoundingClientRect();
      const windowHeight = window.innerHeight;
      const elementTop = rect.top;
      const elementHeight = rect.height;
      // Normalize: 0 when element top enters viewport, 1 when element bottom leaves
      const raw = (windowHeight - elementTop) / (windowHeight + elementHeight);
      const clamped = Math.max(0, Math.min(1, raw));
      setDepth(clamped);
    }

    window.addEventListener("scroll", update, { passive: true });
    update();
    return () => window.removeEventListener("scroll", update);
  }, [ref]);

  return depth;
}

import { useRef, useEffect, useState } from "react";
import { motion, useInView } from "motion/react";

/**
 * TextReveal — animates text in line by line with a staggered slide-up effect.
 * Uses IntersectionObserver to trigger when the element enters the viewport.
 * Words appear individually for a cinematic feel.
 */
export function TextReveal({ children, delay = 0, stagger = 0.015, once = true, className = "", style = {} }) {
  const ref = useRef(null);
  const isInView = useInView(ref, { once, margin: "-50px" });

  const text = typeof children === "string" ? children : "";
  const words = text.split(" ");

  return (
    <span
      ref={ref}
      className={className}
      style={{ display: "inline", ...style }}
    >
      {words.map((word, i) => (
        <span
          key={i}
          style={{
            display: "inline-block",
            overflow: "hidden",
            marginRight: "0.28em",
            verticalAlign: "top",
          }}
        >
          <motion.span
            style={{ display: "inline-block" }}
            initial={{ y: "110%", opacity: 0 }}
            animate={isInView ? { y: 0, opacity: 1 } : { y: "110%", opacity: 0 }}
            transition={{
              duration: 0.32,
              ease: [0.22, 1, 0.36, 1],
              delay: delay + i * stagger,
            }}
          >
            {word}
          </motion.span>
        </span>
      ))}
    </span>
  );
}

/**
 * LineReveal — reveals a block of children with a fade+slide when in view.
 */
export function LineReveal({ children, delay = 0, className = "", style = {} }) {
  const ref = useRef(null);
  const isInView = useInView(ref, { once: true, margin: "-40px" });

  return (
    <motion.div
      ref={ref}
      className={className}
      style={style}
      initial={{ opacity: 0, y: 10 }}
      animate={isInView ? { opacity: 1, y: 0 } : { opacity: 0, y: 10 }}
      transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1], delay }}
    >
      {children}
    </motion.div>
  );
}

/**
 * StaggerChildren — wraps children and staggers their entrance.
 */
export function StaggerChildren({ children, staggerDelay = 0.025, className = "", style = {} }) {
  const ref = useRef(null);
  const isInView = useInView(ref, { once: true, margin: "-30px" });

  return (
    <div ref={ref} className={className} style={style}>
      {Array.isArray(children) ?
        children.map((child, i) => (
          <motion.div
            key={i}
            initial={{ opacity: 0, y: 8 }}
            animate={isInView ? { opacity: 1, y: 0 } : { opacity: 0, y: 8 }}
            transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1], delay: i * staggerDelay }}
          >
            {child}
          </motion.div>
        )) : (
          <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={isInView ? { opacity: 1, y: 0 } : { opacity: 0, y: 8 }}
            transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1], delay: 0 }}
          >
            {children}
          </motion.div>
        )
      }
    </div>
  );
}

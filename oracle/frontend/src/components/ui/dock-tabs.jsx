"use client";

import { useRef } from "react";
import { motion, useMotionValue, useReducedMotion, useSpring, useTransform } from "motion/react";

function DockIcon({ item, active, onSelect, mouseX, index }) {
  const ref = useRef(null);
  const reduce = useReducedMotion();
  const Icon = item.icon;

  const distance = useTransform(mouseX, (val) => {
    const bounds = ref.current?.getBoundingClientRect() ?? { x: 0, width: 0 };
    return val - bounds.x - bounds.width / 2;
  });

  const liftSync = useTransform(distance, [-130, 0, 130], [0, -6, 0]);
  const lift = useSpring(liftSync, { mass: 0.12, stiffness: 170, damping: 20 });

  const scaleSync = useTransform(distance, [-130, 0, 130], [1, 1.12, 1]);
  const scale = useSpring(scaleSync, { mass: 0.1, stiffness: 200, damping: 18 });

  return (
    <motion.button
      ref={ref}
      type="button"
      className={`terminal-dock-button ${active ? "is-active" : ""}`}
      style={reduce ? undefined : { y: lift, scale }}
      onClick={() => onSelect(item.key)}
      initial={{ opacity: 0, y: 24, rotateZ: -2 }}
      animate={{ opacity: 1, y: 0, rotateZ: 0 }}
      transition={{ delay: 0.06 * index, type: "spring", stiffness: 280, damping: 22, mass: 0.8 }}
      whileTap={reduce ? undefined : { scale: 0.92 }}
      aria-label={item.label}
      title={item.label}
    >
      <Icon size={18} />
      <span>{item.label}</span>
    </motion.button>
  );
}

export function DockTabs({ items, activeKey, onSelect }) {
  const mouseX = useMotionValue(Infinity);

  return (
    <motion.nav
      className="terminal-dock"
      aria-label="Primary navigation"
      onMouseMove={(event) => mouseX.set(event.clientX)}
      onMouseLeave={() => mouseX.set(Infinity)}
      initial={{ y: 20, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      transition={{ type: "spring", stiffness: 220, damping: 24, delay: 0.08 }}
    >
      {items.map((item, i) => (
        <DockIcon
          key={item.key}
          item={item}
          active={activeKey === item.key}
          onSelect={onSelect}
          mouseX={mouseX}
          index={i}
        />
      ))}
    </motion.nav>
  );
}

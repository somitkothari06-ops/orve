import { motion } from "motion/react";

/**
 * AnimatedGauge — a circular SVG gauge that animates to its position.
 * Replaces the flat value-arc with a beautiful animated arc.
 * Monochrome: uses var(--up), var(--down), var(--silver) only.
 */
export function AnimatedGauge({ position, tone, value, suffix = "%", label }) {
  const color =
    tone === "up" ? "var(--up)" : tone === "down" ? "var(--down)" : "var(--silver)";
  const glowColor =
    tone === "up" ? "var(--up-glow)" : tone === "down" ? "var(--down-glow)" : "var(--silver-glow)";

  const radius = 52;
  const strokeWidth = 6;
  const circumference = 2 * Math.PI * radius;
  // Position is 0-100, map to arc: start at 135deg, sweep 270deg
  const sweep = (position / 100) * 270;
  const dashOffset = circumference - (sweep / 360) * circumference;

  return (
    <div style={{ position: "relative", width: 140, height: 140 }}>
      <svg width="140" height="140" viewBox="0 0 140 140" style={{ transform: "rotate(135deg)" }}>
        {/* Background track */}
        <circle
          cx="70"
          cy="70"
          r={radius}
          fill="none"
          stroke="var(--line)"
          strokeWidth={strokeWidth}
          strokeLinecap="round"
          strokeDasharray={circumference}
          style={{ opacity: 0.4 }}
        />
        {/* Active arc */}
        <motion.circle
          cx="70"
          cy="70"
          r={radius}
          fill="none"
          stroke={color}
          strokeWidth={strokeWidth}
          strokeLinecap="round"
          strokeDasharray={circumference}
          initial={{ strokeDashoffset: circumference }}
          animate={{ strokeDashoffset: dashOffset }}
          transition={{ duration: 1.2, ease: [0.22, 1, 0.36, 1], delay: 0.3 }}
          style={{
            filter: `drop-shadow(0 0 8px ${glowColor})`,
          }}
        />
      </svg>
      <div
        style={{
          position: "absolute",
          inset: 0,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "center",
        }}
      >
        <motion.div
          className="mono"
          initial={{ opacity: 0, scale: 0.5 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1], delay: 0.6 }}
          style={{
            fontSize: 28,
            fontWeight: 600,
            color: "var(--ink)",
            lineHeight: 1,
            letterSpacing: "-0.02em",
          }}
        >
          {value}
          <span style={{ fontSize: 14, marginLeft: 2, color: "var(--ink-3)" }}>{suffix}</span>
        </motion.div>
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 0.5, delay: 0.9 }}
          style={{ fontSize: 10, color: "var(--ink-4)", marginTop: 4, textTransform: "uppercase", letterSpacing: "0.1em" }}
        >
          {label}
        </motion.div>
      </div>
    </div>
  );
}

/**
 * PulsingDot — a status dot that pulses with a glow.
 * Monochrome: green/red/gray only.
 */
export function PulsingDot({ status, size = 8 }) {
  const color =
    status === "green" ? "var(--up)" : status === "red" ? "var(--down)" : "var(--flat)";
  const glow =
    status === "green" ? "var(--up-glow)" : status === "red" ? "var(--down-glow)" : "var(--silver-glow)";

  return (
    <div style={{ position: "relative", width: size, height: size }}>
      <motion.div
        animate={{ scale: [1, 1.6, 1], opacity: [0.4, 0, 0.4] }}
        transition={{ duration: 2, repeat: Infinity, ease: "easeInOut" }}
        style={{
          position: "absolute",
          inset: -4,
          borderRadius: "50%",
          background: glow,
        }}
      />
      <div
        style={{
          width: size,
          height: size,
          borderRadius: "50%",
          background: color,
          boxShadow: `0 0 8px ${glow}`,
          position: "relative",
          zIndex: 1,
        }}
      />
    </div>
  );
}

/**
 * AnimatedBorder — a card with a subtle animated border shimmer.
 * Monochrome: uses ink/accent/line only.
 */
export function AnimatedBorder({ children, className = "", style = {}, active = true }) {
  return (
    <div
      className={`animated-border-wrap ${className}`}
      style={{ position: "relative", borderRadius: "var(--radius)", ...style }}
    >
      <div
        className="animated-border-bg"
        style={{
          position: "absolute",
          inset: -1,
          borderRadius: "calc(var(--radius) + 1px)",
          padding: 1,
          background: active
            ? "linear-gradient(90deg, var(--line), var(--accent), var(--ink), var(--line))"
            : "var(--line)",
          backgroundSize: active ? "200% 100%" : "100% 100%",
          animation: active ? "border-shimmer 4s linear infinite" : "none",
          opacity: active ? 0.6 : 1,
          zIndex: 0,
        }}
      />
      <div style={{ position: "relative", zIndex: 1, borderRadius: "var(--radius)", overflow: "hidden" }}>
        {children}
      </div>
    </div>
  );
}

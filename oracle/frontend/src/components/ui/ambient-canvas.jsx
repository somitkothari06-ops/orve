import { useRef, useEffect } from "react";

/**
 * AmbientCanvas — multi-mode atmospheric particle system.
 * Modes:
 *   "neural"  — connected-node plexus (BLACK NEURAL)
 *   "void"    — slow floating dust motes (THE VOID)
 *   "thermal" — rising energy particles (THERMAL)
 */
export function AmbientCanvas({ mode = "neural", opacity = 0.5 }) {
  const canvasRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    let raf;

    function resize() {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = canvas.offsetWidth * dpr;
      canvas.height = canvas.offsetHeight * dpr;
      ctx.scale(dpr, dpr);
    }
    resize();
    window.addEventListener("resize", resize);

    const w = () => canvas.offsetWidth;
    const h = () => canvas.offsetHeight;

    if (mode === "neural") {
      const nodes = Array.from({ length: 35 }, () => ({
        x: Math.random() * w(), y: Math.random() * h(),
        vx: (Math.random() - 0.5) * 0.2, vy: (Math.random() - 0.5) * 0.2,
        r: 1 + Math.random() * 1.2,
      }));
      function draw() {
        const cw = w(), ch = h();
        ctx.clearRect(0, 0, cw, ch);
        for (const n of nodes) {
          n.x += n.vx; n.y += n.vy;
          if (n.x < 0 || n.x > cw) n.vx *= -1;
          if (n.y < 0 || n.y > ch) n.vy *= -1;
        }
        for (let i = 0; i < nodes.length; i++) {
          for (let j = i + 1; j < nodes.length; j++) {
            const dx = nodes[i].x - nodes[j].x;
            const dy = nodes[i].y - nodes[j].y;
            const dist = Math.sqrt(dx * dx + dy * dy);
            if (dist < 160) {
              ctx.beginPath();
              ctx.moveTo(nodes[i].x, nodes[i].y);
              ctx.lineTo(nodes[j].x, nodes[j].y);
              ctx.strokeStyle = `rgba(255,255,255,${(1 - dist / 160) * 0.04})`;
              ctx.lineWidth = 0.5;
              ctx.stroke();
            }
          }
          ctx.beginPath();
          ctx.arc(nodes[i].x, nodes[i].y, nodes[i].r, 0, Math.PI * 2);
          ctx.fillStyle = `rgba(255,255,255,${0.04 + Math.random() * 0.04})`;
          ctx.fill();
        }
        raf = requestAnimationFrame(draw);
      }
      raf = requestAnimationFrame(draw);
    } else if (mode === "void") {
      const particles = Array.from({ length: 25 }, () => ({
        x: Math.random() * w(), y: Math.random() * h(),
        r: Math.random() * 2 + 0.3,
        speed: Math.random() * 0.15 + 0.05,
        angle: Math.random() * Math.PI * 2,
        drift: Math.random() * 0.2 + 0.05,
        opacity: Math.random() * 0.2 + 0.05,
      }));
      function draw() {
        const cw = w(), ch = h();
        ctx.clearRect(0, 0, cw, ch);
        for (const p of particles) {
          p.angle += 0.002;
          p.x += Math.cos(p.angle) * p.drift;
          p.y -= p.speed;
          if (p.y < -10) { p.y = ch + 10; p.x = Math.random() * cw; }
          if (p.x < -10) p.x = cw + 10;
          if (p.x > cw + 10) p.x = -10;
          ctx.beginPath();
          ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
          ctx.fillStyle = `rgba(255,255,255,${p.opacity * (0.5 + 0.5 * Math.sin(Date.now() * 0.001))})`;
          ctx.fill();
        }
        raf = requestAnimationFrame(draw);
      }
      raf = requestAnimationFrame(draw);
    } else if (mode === "thermal") {
      const particles = Array.from({ length: 30 }, () => ({
        x: Math.random() * w(), y: Math.random() * h(),
        r: Math.random() * 3 + 0.5,
        speed: Math.random() * 0.3 + 0.1,
        opacity: Math.random() * 0.2 + 0.05,
        hue: 30 + Math.random() * 30,
      }));
      function draw() {
        const cw = w(), ch = h();
        ctx.clearRect(0, 0, cw, ch);
        for (const p of particles) {
          p.y -= p.speed;
          p.x += Math.sin(Date.now() * 0.001 + p.y * 0.01) * 0.2;
          if (p.y < -10) { p.y = ch + 10; p.x = Math.random() * cw; }
          ctx.beginPath();
          ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
          ctx.fillStyle = `hsla(${p.hue}, 60%, 60%, ${p.opacity * 0.6})`;
          ctx.fill();
          ctx.beginPath();
          ctx.arc(p.x, p.y, p.r * 2.5, 0, Math.PI * 2);
          ctx.fillStyle = `hsla(${p.hue}, 60%, 60%, ${p.opacity * 0.08})`;
          ctx.fill();
        }
        raf = requestAnimationFrame(draw);
      }
      raf = requestAnimationFrame(draw);
    }

    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("resize", resize);
    };
  }, [mode]);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      style={{
        position: "absolute", inset: 0, width: "100%", height: "100%",
        pointerEvents: "none", zIndex: 1, opacity,
      }}
    />
  );
}

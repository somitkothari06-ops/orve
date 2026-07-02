const STYLES = `
.landing-root {
  --bg: #000;
  --ink: #fff;
  --ink-70: rgba(255,255,255,0.7);
  --ink-50: rgba(255,255,255,0.5);
  --ink-30: rgba(255,255,255,0.3);
  --ink-15: rgba(255,255,255,0.15);
  --ink-10: rgba(255,255,255,0.10);
  --ink-06: rgba(255,255,255,0.06);
  --ink-04: rgba(255,255,255,0.04);
  --gold: #c8a45a;
  --gold-dim: rgba(200,164,90,0.15);
  --gold-border: rgba(200,164,90,0.25);
  --sans: 'Inter', system-ui, sans-serif;
  --mono: 'JetBrains Mono', 'SF Mono', monospace;
}
.landing-root { font-size: 10px; background: #000; color: var(--ink); }
.landing-root .noise {
  position: fixed; inset: 0; pointer-events: none; z-index: 1000;
  opacity: 0.03;
  background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='noise'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23noise)'/%3E%3C/svg%3E");
  background-repeat: repeat; background-size: 128px 128px;
}
.landing-root .chapter-panel {
  background: rgba(0,0,0,0.3); backdrop-filter: blur(24px); -webkit-backdrop-filter: blur(24px);
  border: 1px solid var(--ink-10); border-radius: 2px;
}
.landing-root .glass-panel {
  background: rgba(255,255,255,0.03); backdrop-filter: blur(32px); -webkit-backdrop-filter: blur(32px);
  border: 1px solid var(--ink-10); border-radius: 2px;
}
.landing-root .gold-border { border-color: var(--gold-border); }
.landing-root .label {
  font-family: var(--mono); font-size: 1rem; letter-spacing: 0.2em;
  text-transform: uppercase; color: var(--gold);
}
.landing-root .headline {
  font-family: var(--sans); font-size: clamp(3.2rem, 5vw, 6.4rem); font-weight: 700;
  letter-spacing: -0.03em; line-height: 1.0; color: var(--ink);
}
.landing-root .headline-xl {
  font-family: var(--sans); font-size: clamp(4.8rem, 8vw, 12rem); font-weight: 900;
  letter-spacing: -0.05em; line-height: 0.9; color: var(--ink);
}
.landing-root .body-text {
  font-family: var(--sans); font-size: 1.5rem; font-weight: 400;
  line-height: 1.7; color: var(--ink-50);
}
.landing-root .mono-num {
  font-family: var(--mono); font-weight: 500; color: var(--gold);
}
.landing-root .btn-primary {
  display: inline-flex; align-items: center; gap: 0.8rem;
  padding: 1.4rem 3.2rem; background: #111; color: #fff;
  font-family: 'Inter','SF Pro',system-ui,sans-serif; font-size: 1.3rem; font-weight: 600;
  letter-spacing: 0.05em; text-transform: uppercase; border: 2px solid #111;
  cursor: pointer; transition: opacity 0.2s ease, transform 0.2s ease;
  text-decoration: none;
}
.landing-root .btn-primary:hover { opacity: 0.85; transform: translateY(-1px); }
.landing-root .btn-ghost {
  display: inline-flex; align-items: center; gap: 0.8rem;
  padding: 1.4rem 3.2rem; background: #fff; color: #111;
  font-family: 'Inter','SF Pro',system-ui,sans-serif; font-size: 1.3rem; font-weight: 600;
  letter-spacing: 0.05em; text-transform: uppercase;
  border: 2px solid #111; cursor: pointer;
  transition: opacity 0.2s ease, transform 0.2s ease;
  text-decoration: none;
}
.landing-root .btn-ghost:hover { border-color: var(--ink-50); color: var(--ink); transform: translateY(-1px); }
.landing-root .method-badge {
  display: inline-flex; align-items: center; padding: 0.4rem 1rem;
  background: var(--gold-dim); border: 1px solid var(--gold-border);
  font-family: var(--mono); font-size: 0.9rem; letter-spacing: 0.1em;
  color: var(--gold); text-transform: uppercase;
}
.landing-root .scroll-indicator { animation: landingScrollBounce 2s ease-in-out infinite; }
@keyframes landingScrollBounce {
  0%, 100% { transform: translateY(0); opacity: 0.6; }
  50% { transform: translateY(6px); opacity: 1; }
}
.landing-root .fade-up { animation: landingFadeUp 0.8s cubic-bezier(0.16, 1, 0.3, 1) forwards; }
@keyframes landingFadeUp {
  from { opacity: 0; transform: translateY(20px); }
  to { opacity: 1; transform: translateY(0); }
}
.landing-root .number-glow { text-shadow: 0 0 30px rgba(200, 164, 90, 0.4); }
.landing-root .stat-bar {
  height: 1px; background: linear-gradient(90deg, var(--gold) 0%, transparent 100%);
  transform-origin: left;
}
.landing-root .rule { height: 1px; background: var(--ink-10); width: 100%; }
.landing-root .signin-input {
  width: 100%; padding: 1.4rem 0; background: transparent; border: none;
  border-bottom: 1px solid var(--ink-15); color: var(--ink);
  font-family: var(--sans); font-size: 1.5rem; font-weight: 400;
  outline: none; transition: border-color 0.3s ease;
}
.landing-root .signin-input::placeholder { color: var(--ink-30); }
.landing-root .signin-input:focus { border-bottom-color: var(--gold); }
.landing-root .prov-badge {
  display: inline-flex; align-items: center; gap: 0.4rem;
  padding: 0.2rem 0.6rem; font-family: var(--mono); font-size: 0.8rem;
  letter-spacing: 0.05em; border-radius: 1px;
}
.landing-root .prov-verified { background: rgba(52, 199, 89, 0.1); border: 1px solid rgba(52, 199, 89, 0.25); color: #34c759; }
.landing-root .prov-claim { background: rgba(255, 159, 10, 0.1); border: 1px solid rgba(255, 159, 10, 0.25); color: #ff9f0a; }
`;

export default function LandingStyles() {
  return <style>{STYLES}</style>;
}

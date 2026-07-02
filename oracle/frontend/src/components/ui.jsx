import { motion, useReducedMotion } from "motion/react";
/** A bordered content panel with an editorial eyebrow label and optional
 * top-right slot. The single source of panel chrome for the whole app.
 * Lifts subtly on hover for an interactive feel; honors reduced-motion. */
export function Panel({ label, aside, children, style, pad = 18, interactive = true, }) {
    const reduce = useReducedMotion();
    return (<motion.section whileHover={interactive && !reduce ? { borderColor: "var(--line-strong)" } : undefined} transition={{ duration: 0.2 }} style={{
            background: "var(--panel)",
            border: "1px solid var(--line)",
            borderRadius: "var(--radius)",
            padding: pad,
            ...style,
        }}>
      {(label || aside) && (<header style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                marginBottom: 14,
            }}>
          {label && <span className="eyebrow">{label}</span>}
          {aside}
        </header>)}
      {children}
    </motion.section>);
}
/** A labelled statistic: small caption, large mono figure. */
export function Stat({ caption, value, sub, tone = "default", size = "md", }) {
    const color = tone === "up" ? "var(--up)" : tone === "down" ? "var(--down)" : tone === "accent" ? "var(--silver)" : "var(--ink)";
    const fontSize = { sm: 15, md: 19, lg: 26, xl: 38 }[size];
    return (<div style={{ minWidth: 0 }}>
      <div style={{ fontSize: 11, color: "var(--ink-4)", marginBottom: 3, letterSpacing: 0.2 }}>{caption}</div>
      <div className="mono" style={{ fontSize, color, fontWeight: 500, lineHeight: 1.1 }}>
        {value}
      </div>
      {sub && <div style={{ fontSize: 11, color: "var(--ink-4)", marginTop: 4 }}>{sub}</div>}
    </div>);
}
/** A definition row inside a key/value list. */
export function Row({ label, value, tone }) {
    const color = tone === "up" ? "var(--up)" : tone === "down" ? "var(--down)" : "var(--ink)";
    return (<div style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "baseline",
            padding: "8px 0",
            borderBottom: "1px solid var(--line-soft)",
            gap: 16,
        }}>
      <span style={{ color: "var(--ink-3)" }}>{label}</span>
      <span className="mono" style={{ color, fontWeight: 500 }}>
        {value}
      </span>
    </div>);
}
export function Grid({ cols, gap = 14, children, style }) {
    return (<div className="auto-grid" style={{ "--cols": cols, "--gap": `${gap}px`, ...style }}>{children}</div>);
}
/** Shows the golden-rule guard result: either a reassuring "every number
 * checks out" badge, or a warning listing numbers the model emitted that we
 * did not compute (so the user knows not to trust them). */
export function GuardBadge({ ok, unverified }) {
    if (ok) {
        return (<div style={{ display: "inline-flex", alignItems: "center", gap: 7, marginTop: 14, fontSize: 11.5, color: "var(--up)", background: "var(--up-dim)", border: "1px solid var(--up)", borderRadius: 4, padding: "5px 10px" }}>
        <span style={{ width: 6, height: 6, borderRadius: "50%", background: "var(--up)" }}/>
        Every number here was computed in Python — none invented by the model.
      </div>);
    }
    return (<div style={{ marginTop: 14, fontSize: 11.5, color: "var(--ink-3)", lineHeight: 1.5 }}>
      Not in our computation: <span className="mono" style={{ color: "var(--ink-2)" }}>{unverified.join(", ")}</span>
    </div>);
}
/** Render the LLM narrative's light markdown: lines starting with # become
 * editorial headings, the remaining lines in each block become paragraphs.
 * Handles a heading and its body in the same block (single newline between). */
export function renderMarkdownBlocks(text, headingSize = 18) {
    return text.split(/\n{2,}/).map((block, i) => {
        const lines = block.split("\n");
        const headingMatch = lines[0].match(/^#{1,3}\s+(.*)/);
        const heading = headingMatch ? headingMatch[1] : null;
        const body = (heading ? lines.slice(1) : lines).join(" ").trim();
        return (<div key={i}>
        {heading && (<h3 className="serif" style={{ fontSize: headingSize, fontWeight: 500, color: "var(--ink)", margin: "20px 0 6px", letterSpacing: "-0.01em" }}>
            {heading}
          </h3>)}
        {body && <p style={{ margin: "0 0 10px", lineHeight: 1.7, color: "var(--ink-2)", maxWidth: 680 }}>{body}</p>}
      </div>);
    });
}

# ORVE — Stitch UI Redesign Prompt

## What ORVE is
ORVE is a professional stock research terminal for Indian equities (NSE/BSE).
Target user: serious retail investor in India who wants institutional-quality
analysis without a Bloomberg terminal. Think: the person who reads annual reports
on weekends, not someone checking prices on Zerodha.

The product is NOT a trading app. It is a research terminal. The emotional register
should be: calm, precise, trustworthy, intellectually serious. Like a well-designed
investment research report, not a fintech app trying to feel exciting.

---

## Current stack
- React + Vite frontend
- Dark background (#0a0a0a / near-black) with light text
- Existing CSS variables: --bg, --panel, --panel-2, --panel-3, --ink, --ink-3, --ink-4, --ink-5, --up (green), --down (red), --accent
- Monospace font for numbers (class: mono), serif for headings (class: serif)
- Uses lucide-react for icons
- Framer Motion / motion/react for animations
- Custom design system: TiltCard, PageTransition, StaggerSet, Float, Drift

---

## The problem with current UI
The current UI is functional but looks assembled, not designed:
- Inconsistent card spacing and border weights
- The bottom navigation dock (18 tabs) is crowded and hard to scan
- Numbers and labels compete — hierarchy isn't clear at a glance
- Color usage is arbitrary — too much red/green creates visual noise
- The left assumption panel in Workbench floats disconnected
- Mobile is unusable
- No sense of "place" — every tab looks like every other tab

---

## What we want

### Overall aesthetic
**Terminal noir meets Bloomberg editorial.**
- Near-black background (#080808 or #0c0d0f)
- Off-white text (#e8e6e0) — warm, not clinical
- Single accent color: deep amber (#d4a843) for verdicts, key numbers, highlights — NOT blue, NOT generic green/red as primary accent
- Green (#22c55e) and Red (#ef4444) reserved ONLY for up/down returns and BUY/AVOID verdicts
- Hairline borders (1px, opacity 0.12) — nothing chunky
- Numbers in a high-quality tabular monospace (IBM Plex Mono or JetBrains Mono)
- Headings in a serif with optical weight (Playfair Display or Editorial New)
- Body/labels in a clean geometric sans (Inter or Geist)

### Layout philosophy
**One primary number per screen. Everything else supports it.**
- The ORVE Score on Intelligence tab should dominate — 72px, centered, everything else satellite
- Workbench: the fair value number is the hero — bear/base/bull beneath it, sensitivity as context not clutter
- Snapshot: the upside/downside % is the headline — price is secondary
- Never show more than 3 equally-weighted things in a row

### Navigation
Replace the 18-icon bottom dock with a **two-tier system:**
- **Primary rail (left side, vertical, 5 items):** Snapshot · Intelligence · Workbench · VEDA · Journal
- **Secondary tab bar (horizontal, slim, appears in context):** All other tabs (Range, Fundamentals, Trends, Story, Blend, Macro, Peers, Earnings, Options, Alerts, Discover, Track Record, Watchlist, Portfolio)
- The primary rail is always visible. Secondary tabs appear as a slim pill row below the stock header only when a ticker is loaded.
- On mobile: bottom rail with 5 primary icons only, secondary tabs accessible via "More" sheet.

### Key screens to redesign

**1. Snapshot tab**
Current: grid of cards that all look the same.
New: editorial layout.
- Top: large company name (serif, 28px) + ticker + live price (mono, 24px) — one line
- Hero: "Undervalued by 41.9%" in 48px serif, colored by direction
- Below: three columns — Valuation spectrum bar | ORVE Score ring | VEDA verdict chip
- Rationale section: clean bulleted list with left-accent bar, no card borders
- Signals: horizontal pill row, not a grid

**2. Intelligence tab**
Current: multiple cards with equal weight.
New: hierarchy.
- ORVE Score: huge centered number (72px mono) + ring visualization + BUY/WATCH/AVOID chip
- Pillar breakdown: horizontal bar set, 5 bars, label left, score right, fill colored by score (not arbitrary colors)
- Thesis: two-column — Drivers (left, green accent) | Triggers (right, amber accent)
- Data confidence: small badge, not a full section

**3. Workbench tab**
Current: left panel (sliders) + right content (cards).
New: split that feels intentional.
- Left panel: narrower (260px), titled "Assumptions", each slider with the current value as large type
- Right: method name as eyebrow, fair value as 56px mono, vs-price as 16px colored
- Bear/Bull range: a single horizontal range bar, not text
- Cross-check: one line, not a card
- Sensitivity: horizontal tornado, cleaner — param name | red bar ← center → green bar | ±% labels
- Margin of Safety: large colored %, threshold shown as a tick mark on a scale

**4. Journal tab**
Current: list of cards.
New: timeline layout.
- Vertical timeline line on the left
- Each entry: date on the left of the line, card on the right
- Review-due entries: amber left border, not a full amber box
- Sell-thesis prompts: subtle, not alarming

**5. Track Record tab**
Current: blocks + table.
New: scorecard layout.
- Three large verdict blocks across the top (BUY / WATCH / AVOID), each with a prominent avg return at the primary horizon
- Below: a clean table with alternating subtle row shading, no heavy borders

### Component standards
- **Cards:** no border-radius > 8px. Prefer hairline borders over filled backgrounds for secondary cards.
- **Numbers:** always tabular-nums. Positive returns: #22c55e. Negative: #ef4444. Neutral/secondary: #a09d96.
- **Labels:** ALL CAPS, 10px, 0.08em letter-spacing, color: #6b6762.
- **Buttons:** two types only — Primary (amber fill, dark text, 8px radius) | Ghost (hairline border, text matches context)
- **Sliders:** custom track, 2px height, thumb as 12px circle, amber fill for active portion
- **Chips/badges:** 4px radius, no heavy fills — prefer colored text on subtle tinted background
- **Alerts/banners:** left border only (3px solid), transparent background, no heavy box

### Motion
- Page transitions: 180ms fade + 8px Y translate. Nothing bouncy.
- Number changes: count-up animation when a value updates (especially on slider drag in Workbench)
- Hover states: opacity 0.8, no scale transforms on data elements (only on buttons)
- Loading: skeleton shimmer in the same color family as the background, not a contrasting gray

### What NOT to do
- No gradient backgrounds
- No glassmorphism / frosted blur effects
- No cards with heavy drop shadows
- No colorful icons — all icons #6b6762, active state #e8e6e0
- No emoji in UI
- No progress circles/rings for data values (the ORVE score ring is the exception)
- No more than 3 font sizes per screen
- Do not use blue as an accent anywhere
- Do not make the nav tab labels all-caps (they should be Title Case, readable)

---

## Deliverable
A complete React component redesign for:
1. The shell (TerminalView.jsx) — nav rail + secondary tabs + stock header
2. Snapshot.jsx
3. Intelligence.jsx
4. Valuation.jsx (Workbench)
5. Journal.jsx
6. TrackRecord.jsx

Maintain all existing functionality exactly. This is a visual redesign only — no logic changes, no API changes. All existing className hooks, data props, and event handlers should be preserved or mapped to equivalents.

Use the existing CSS variable names where possible. Add new variables for the new color palette at the top of the main CSS file.

Output each component as a complete file replacement.

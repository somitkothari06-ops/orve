# ORVE Website Audit — 2026-07-06

Scope: the **desktop terminal** web product (not the data pipeline, which is separately ~done).
Direction set by owner: **no payments, no mobile yet — make the website itself properly good first.**

Method: code review of `oracle/frontend/src` (21 screens, ~9,600 lines) + the 2026-07-05 QA report, cross-checked against what Spec 1 & Spec 2 already fixed. A live click-through is still worth doing to confirm current-state UX (noted where relevant).

---

## 0. Baseline is GOOD — most of the old QA report is already fixed

The 2026-07-05 QA report (34 findings) predates our work. Spec 1 + Spec 2 resolved the scary + structural ones:
- ✅ Valuation HTTP 500 on WACC−TGR≤0.025 (BUG-025)
- ✅ Tab-nav deadlock that made Discover/Journal/Track Record never render + corrupted navigation (BUG-015/016/024)
- ✅ Terminal-growth slider no-op (BUG-031)
- ✅ Negative fair value for loss-makers (BUG-029)
- ✅ Raw error keys ("CROSS-CHECK PRIMARY_NA") (BUG-014)
- ✅ Dock overflow — resolved by the 19→9 tab consolidation (BUG-020)
- ✅ Brain import crash, MoS label, .NS resolution, utcnow, useCallback deps, unused vars, TiltCard props, Story raw-JSON error, dev-shell error copy (BUG-001/002/004/007/008/010/011/013/018/022)

So the terminal is structurally sound. What remains is **completeness, trust, and coherence** — turning a working tool into a product people rely on.

---

## 1. 🔴 Real gaps before you let *other* people in (not blockers for a solo beta)

- **Data isolation (BUG-030) — STILL OPEN.** `price_alert`, `veda_portfolio_holding`, and `decision_log` (journal) tables have **no `user_id`** — only VEDA's universe does. Two real users would share one global set of alerts/portfolio/journal. Fine while it's just you; **must fix before a second user**. It's a schema migration + scoping every query.
- **Security (BUG-005).** Supabase anon key in frontend + confirm **Row-Level Security** is on so users can't read others' rows. Owner action + verification.

## 2. 🟡 Trust & value — what makes a research terminal worth using

- **Provenance is invisible.** The backend already tags every number with a source + verification (`contract.py`), but the UI doesn't surface it. For a *research* tool, "where does this number come from?" is the trust anchor — add provenance chips/tooltips on key figures. **High leverage, uniquely yours.**
- **Concall promise-tracking — not built.** Your flagship differentiator (did management deliver what they promised last quarter?). Nobody does this well. Big build, big payoff.
- **First-run / onboarding.** What does a brand-new user see and do? Discover is the home now — is it obviously "start here"? A cold user with no ticker loaded needs a clear first action.
- **VEDA starter universe.** VEDA opens empty until you add stocks — a dead first impression. Ship a sensible default universe (e.g. Nifty 100) so it's alive on day one.

## 3. 🟢 Coherence & completeness (the "properly built" work)

- **Front-door overlap (D1).** Snapshot and Intelligence cover similar ground. Decide the canonical entry screen and make the other clearly secondary, so the terminal has one obvious "home for a stock."
- **Consistent empty / loading / error states** across all 9 tabs. Some screens handle "no data" gracefully; others may show blanks or partial UI. Needs a screen-by-screen pass (live click-through).
- **Portfolio null cost (BUG-019).** Holdings show null cost/P&L until a VEDA run exists — needs a graceful "add your buy price" path, not blank cells.
- **Position sizing (BUG-026).** Two divergent algorithms exist; pick the authoritative one and remove the other so the number is trustworthy.

## 4. ⚪ Polish (later — after 1–3)

- Accessibility: 2 moderate axe issues, `#636565` text fails AA contrast (BUG-032). Worth doing, not urgent.
- `parallax.jsx`/`Portfolio.jsx` module-level exports break fast-refresh (BUG-012) — dev-experience nit.
- Hardcoded Render health-ping URL spams errors in offline dev (BUG-006).

---

## Recommended build order (desktop-first, no payments/mobile)

1. **Live click-through** of all 9 tabs with a loaded ticker — confirm each screen is complete, consistent, and dead-end-free. Produces the concrete fix list for #3.
2. **Provenance chips** — the trust layer; highest product leverage, backend data already exists.
3. **First-run + VEDA default universe** — a new user lands somewhere alive and guided.
4. **Front-door decision (D1)** + empty/error/loading consistency pass.
5. **Concall promise-tracking** — the flagship feature (own mini-project).
6. Then, before opening to real users: **BUG-030 multi-user isolation + RLS**.
7. Polish (a11y, nits) last.

Note: #1 needs the app running (I audited code + the QA baseline). Everything here is desktop-terminal scoped — mobile/responsive and payments are explicitly deferred.

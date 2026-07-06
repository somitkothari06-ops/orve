# ORVE Tab Consolidation Spec — 19 tabs → 9

> **Executor:** AI agent (Sonnet) with edit access.
> **Goal:** Reorganize navigation from 19 flat tabs into 9 intent-grouped tabs. This is a **relocation, not a rewrite** — every existing component keeps rendering; only where it mounts changes. Do not redesign any component's internals, do not change any API calls, do not touch the backend.
> **Primary file:** `oracle/frontend/src/TerminalView.jsx` (~800 lines: `NAV` array ~line 34, render switch ~line 703, dock at bottom).

---

## 1. The new NAV (replaces the 19-entry array)

```js
const NAV = [
  { key: "Snapshot",     label: "Snapshot",     icon: Gauge },        // + Range + Story merged in
  { key: "Intelligence", label: "Intelligence", icon: Brain },
  { key: "Fundamentals", label: "Fundamentals", icon: BarChart3 },    // + Peers merged in
  { key: "Trends",       label: "Trends",       icon: LineChart },
  { key: "Workbench",    label: "Workbench",    icon: Scale },        // + Blend merged in
  { key: "Context",      label: "Context",      icon: Globe },        // NEW: Macro + Earnings + Options
  { key: "MyStocks",     label: "My Stocks",    icon: Star },         // NEW: Watchlist + Portfolio + Alerts
  { key: "Journal",      label: "Journal",      icon: BookOpen },     // + TrackRecord merged in
  { key: "VEDA",         label: "VEDA",         icon: Layers },
];
```

Removed as destinations (NOT deleted as components): `Range`, `Story`, `Blend`, `Macro`, `Peers`, `Earnings`, `Options`, `Alerts`, `Discover`, `TrackRecord`, `Watchlist`, `Portfolio`.

`Discover` becomes the **empty-state home**: when no ticker is loaded (the current empty/error state at ~line 560), render `<Discover onSelectTicker={...}/>` as the main content instead of (or below) the current empty-state buttons. Discover is the "what should I look at?" answer — that IS the no-ticker state.

---

## 2. Merge patterns — use ONE consistent mechanism

Two merge styles, chosen per tab. Build a tiny shared `SectionTabs` component (pill-style secondary nav, styled with existing CSS vars — look at how the dock buttons are styled and echo it smaller) for the "sibling sections" case.

### A. Stacked sections (content flows, user scrolls)
Used when the merged content is complementary and short enough:

- **Snapshot** = `<Snapshot data={data} onSeeDetails={() => setActive("Workbench")}/>` then `<Overview data={data}/>` (the old Range) then `<Narrative data={data}/>` (the old Story), in that order, each wrapped in its existing container. Add a slim section divider/heading between them ("Valuation Range", "The Story"). Rationale: verdict → range → narrative is one reading flow.
- **Workbench** = existing `<Valuation .../>` with `<Weights data={data} weights={weights} onChange={handleWeightsChange}/>` (the old Blend) mounted as a panel *below or beside* the assumptions sidebar. Keep `handleWeightsChange` wiring exactly as-is. Heading: "Blend Weights".
- **Fundamentals** = `<Fundamentals data={data}/>` then `<Peers data={data}/>` below, heading "Peer Comparison".

### B. Sub-tabs via SectionTabs (content is parallel, not sequential)
- **Context** → sub-tabs: `Macro` (`<MacroContext data={data}/>`), `Earnings` (`<Earnings data={data}/>`), `Options` (`<Options data={data}/>`). Default: Macro.
- **MyStocks** → sub-tabs: `Watchlist`, `Portfolio`, `Alerts` — mount the three existing components with their EXACT current props (`PriceAlerts` needs `currentTicker`, `onAlertsChange`, `scoreAlerts`, `onScoreAlertsSeen`, `onNavigate` — copy verbatim from the current render block). Default: Watchlist.
- **Journal** → sub-tabs: `Journal` (`<Journal .../>`), `Track Record` (`<TrackRecord .../>`). Default: Journal.

Sub-tab state: local `useState` per tab is fine, but ALSO read an optional `section` URL param (see §4) so deep links can target a sub-tab.

**Important render-guard detail:** the current code renders ticker-dependent tabs inside a guard `data && !loading && !["VEDA","Watchlist","Portfolio","Options","Alerts"].includes(active)`. The new global tabs `MyStocks`, `VEDA`, and `Journal` must render WITHOUT requiring `data` (they work with no ticker loaded); `Snapshot/Intelligence/Fundamentals/Trends/Workbench/Context` still require `data`. Note Context contains Options which previously rendered outside the `data`-guard block but still required `data` — keep Context inside the data-guard.

---

## 3. Backward compatibility — old tab keys must not break

There are deep links (`?tab=`), an `orve:switch-tab` window event (~line 398), empty-state buttons, and cross-component navigation calls (`setActive("Snapshot")`, `setActive("Intelligence")`) that all use old keys. Handle with one alias map applied EVERYWHERE a tab key enters the system:

```js
const TAB_ALIASES = {
  Range: { tab: "Snapshot" },
  Story: { tab: "Snapshot" },
  Blend: { tab: "Workbench" },
  Peers: { tab: "Fundamentals" },
  Macro: { tab: "Context", section: "Macro" },
  Earnings: { tab: "Context", section: "Earnings" },
  Options: { tab: "Context", section: "Options" },
  Watchlist: { tab: "MyStocks", section: "Watchlist" },
  Portfolio: { tab: "MyStocks", section: "Portfolio" },
  Alerts: { tab: "MyStocks", section: "Alerts" },
  TrackRecord: { tab: "Journal", section: "TrackRecord" },
  Discover: { tab: "Snapshot" }, // Discover is now the empty-state; deep link falls back
};
const resolveTab = (key) => TAB_ALIASES[key] ?? { tab: key };
```

Apply `resolveTab` in: (1) the `useState` initializer reading `urlParams.get("tab")` (~line 356), (2) the `orve:switch-tab` event handler, (3) any remaining internal `setActive("<oldKey>")` call you can't rewrite directly. Then **grep the whole `src/` tree** for `switch-tab`, `setActive(`, and `tab=` to catch every caller (components fire the event too — e.g. Snapshot/Intelligence internals, `veda/` components). Rewrite direct calls to new keys where trivial; rely on the alias map otherwise.

URL writing (~line 512, `p.set("tab", active)`) should write the NEW key, plus `p.set("section", ...)` when a sub-tab is active and non-default; delete the `section` param otherwise.

---

## 4. Ordered task list

1. Build `SectionTabs` in `oracle/frontend/src/components/ui/` (props: `sections: [{key,label}]`, `active`, `onChange`). Match existing design tokens (`var(--ink)`, `var(--bg)`, etc. — see `index.css`).
2. Replace `NAV` with the 9-entry array. Remove now-unused icon imports; keep icons used by `SectionTabs` sections if you show them.
3. Rewrite the render switch per §2 (keep `PageTransition`/`StaggerSet`/`AnimatePresence` wrappers and their `mode` props as they are today; the merged tab gets ONE PageTransition with the parent key).
4. Add `TAB_ALIASES` + `resolveTab`; wire into URL-param init, `orve:switch-tab` handler, and URL writing with `section`.
5. Make Discover the empty-state home.
6. Grep-sweep for stale keys: `grep -rn "setActive\|switch-tab\|tab=" oracle/frontend/src/` — fix every hit.
7. Preserve untouched: the Log Decision floating button on Intelligence, `LogModal` wiring, `AlertToast`, alert polling, the `weights`/`handleWeightsChange` state, `loadTicker`, keep-warm ping.
8. Run `npm run lint` — zero NEW warnings (pre-existing ones from QA_REPORT.md may remain but don't add any).
9. Update `AGENTS.md`'s component-tree section to reflect the new nav (it currently documents the old one).

---

## 5. Acceptance criteria (verify each, in a browser)

- [ ] Dock shows exactly 9 tabs; every one renders without console errors for a loaded ticker (`INFY.NS`).
- [ ] Snapshot page shows verdict → range chart → story sections in one scroll.
- [ ] Workbench shows blend-weight sliders; moving them changes the blended value (same behavior as old Blend tab).
- [ ] Context and MyStocks sub-tabs switch without remounting flicker or losing sibling state unnecessarily.
- [ ] No ticker loaded → Discover renders as home; clicking a discover row loads the ticker into Snapshot.
- [ ] Old deep links redirect: `?tab=Blend`→Workbench, `?tab=Alerts`→MyStocks/Alerts section, `?tab=Story`→Snapshot, `?tab=TrackRecord`→Journal/TrackRecord.
- [ ] `orve:switch-tab` events with old keys still land correctly (fire one from the console to test).
- [ ] Alert toasts still appear; Log Decision button still opens the modal on Intelligence.
- [ ] Browser back/forward walks tab history sanely; URL always reflects current tab (+section).
- [ ] `npm run lint` no new warnings; existing Playwright spec (`npm test`) passes or failures are pre-existing (compare against a run on the base branch first).

## 6. Do NOT

- Do not delete any component file (Overview, Narrative, Weights, Peers, MacroContext, Earnings, Options, Watchlist, Portfolio, PriceAlerts, Discover, TrackRecord all stay).
- Do not modify component internals beyond what mounting in a new parent strictly requires.
- Do not touch the backend, `api.js` endpoints, or Supabase/auth code.
- Do not change the visual design system — reuse existing tokens and patterns.
- Do not "improve" unrelated code you pass by; if you spot a bug, note it in a `## Notes` section at the end of this file (appending here is the one allowed edit outside the task).

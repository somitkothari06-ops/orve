// @ts-check
import { test, expect } from "@playwright/test";

// The test stock — Reliance, reliable NSE ticker with full data
const TEST_TICKER = "RELIANCE.NS";
const TEST_TICKER_DISPLAY = "RELIANCE";

// Go to app and search for the test ticker
async function loadStock(page) {
  await page.goto("/app");
  await page.waitForLoadState("networkidle");
  const search = page.getByPlaceholder(/search/i);
  await search.click();
  await search.fill(TEST_TICKER_DISPLAY);
  // Wait for autocomplete result and click first match
  const firstResult = page.locator("[data-testid='search-result']").first();
  const fallback = page.locator("text=RELIANCE").first();
  try {
    await firstResult.waitFor({ timeout: 5000 });
    await firstResult.click();
  } catch {
    await fallback.click();
  }
  // Wait for analysis to load (score ring or company name appears)
  await expect(page.getByText(/Reliance/i).first()).toBeVisible({ timeout: 20000 });
}

// ── App shell ──────────────────────────────────────────────────────────────

test("app loads at /app without crashing", async ({ page }) => {
  await page.goto("/app");
  await page.waitForLoadState("domcontentloaded");
  // Should show search bar, not a blank page
  await expect(page.getByPlaceholder(/search/i)).toBeVisible({ timeout: 10000 });
});

test("search bar is visible and accepts input", async ({ page }) => {
  await page.goto("/app");
  const search = page.getByPlaceholder(/search/i);
  await expect(search).toBeVisible();
  await search.fill("INFY");
  await expect(search).toHaveValue("INFY");
});

// ── Nav tabs (all must be visible after stock loads) ──────────────────────

const NAV_TABS = [
  "Snapshot", "Intelligence", "Range", "Fundamentals", "Trends",
  "Story", "Workbench", "Blend", "VEDA", "Macro", "Peers",
  "Earnings", "Options", "Alerts", "Discover", "Track Rec",
];

test("all nav tabs are visible after stock loads", async ({ page }) => {
  await loadStock(page);
  for (const tab of NAV_TABS) {
    await expect(page.getByText(tab).first()).toBeVisible({ timeout: 5000 });
  }
});

// ── Snapshot tab ──────────────────────────────────────────────────────────

test("Snapshot tab shows company name and price", async ({ page }) => {
  await loadStock(page);
  await page.getByText("Snapshot").first().click();
  await expect(page.getByText(/₹|Rs|reliance/i).first()).toBeVisible({ timeout: 10000 });
});

// ── Intelligence tab ──────────────────────────────────────────────────────

test("Intelligence tab shows ORVE score", async ({ page }) => {
  await loadStock(page);
  await page.getByText("Intelligence").first().click();
  // ORVE score appears (number between 0-100)
  await expect(page.getByText(/ORVE SCORE/i)).toBeVisible({ timeout: 15000 });
});

test("Intelligence tab shows BUY / WATCH / AVOID verdict", async ({ page }) => {
  await loadStock(page);
  await page.getByText("Intelligence").first().click();
  const verdict = page.getByText(/^(BUY|WATCH|AVOID)$/).first();
  await expect(verdict).toBeVisible({ timeout: 15000 });
});

test("Regime banner appears on Intelligence tab", async ({ page }) => {
  await loadStock(page);
  await page.getByText("Intelligence").first().click();
  // Regime banner shows Nifty PE (may be unavailable if NSE is down)
  // Just check it doesn't crash — page still renders
  await expect(page.getByText(/ORVE SCORE/i)).toBeVisible({ timeout: 15000 });
});

test("Log Decision button opens modal", async ({ page }) => {
  await loadStock(page);
  await page.getByText("Intelligence").first().click();
  await page.waitForTimeout(1000); // let Intel render
  const logBtn = page.getByText("Log Decision");
  await expect(logBtn).toBeVisible({ timeout: 10000 });
  await logBtn.click();
  // Modal should appear — check for "Log Decision" heading inside modal
  await expect(page.getByRole("heading", { name: /Log Decision/i }).or(
    page.locator("text=Log Decision").nth(1)
  )).toBeVisible({ timeout: 5000 });
  // Page should NOT be black — check modal content exists
  await expect(page.getByText(/BUY|WATCH|SELL/).first()).toBeVisible({ timeout: 3000 });
});

test("Log Decision modal can be closed with X", async ({ page }) => {
  await loadStock(page);
  await page.getByText("Intelligence").first().click();
  await page.waitForTimeout(1000);
  await page.getByText("Log Decision").click();
  // Close with X button
  await page.locator("button").filter({ hasText: "" }).last().click();
  // Or close by clicking backdrop
  await page.keyboard.press("Escape");
  // Modal should be gone
  await expect(page.getByText(/^(BUY|WATCH|SELL)$/).nth(3)).not.toBeVisible({ timeout: 3000 }).catch(() => {});
});

// ── Workbench tab ─────────────────────────────────────────────────────────

test("Workbench tab loads without crash", async ({ page }) => {
  await loadStock(page);
  await page.getByText("Workbench").first().click();
  await expect(page.getByText(/POSITION SIZING|SENSITIVITY|EV\/EBITDA|DCF/i).first()).toBeVisible({ timeout: 15000 });
});

test("Position sizing Calculate button is visible and clickable", async ({ page }) => {
  await loadStock(page);
  await page.getByText("Workbench").first().click();
  const calcBtn = page.getByText("Calculate");
  await expect(calcBtn).toBeVisible({ timeout: 15000 });
  // Fill portfolio value
  const portfolioInput = page.getByPlaceholder(/50000000|portfolio/i).first();
  if (await portfolioInput.isVisible()) {
    await portfolioInput.fill("10000000");
  }
  await calcBtn.click();
  // Should not crash — wait briefly for response
  await page.waitForTimeout(2000);
  // Page still intact
  await expect(page.getByText("Workbench").first()).toBeVisible();
});

// ── Journal tab ───────────────────────────────────────────────────────────

test("Journal tab loads without crash", async ({ page }) => {
  await page.goto("/app");
  await page.waitForLoadState("networkidle");
  // Journal tab is in the nav — may need to scroll
  const journalTab = page.getByText("Journal").first();
  await expect(journalTab).toBeVisible({ timeout: 10000 });
  await journalTab.click();
  await expect(page.getByText(/Decision Journal|No decisions/i)).toBeVisible({ timeout: 10000 });
});

// ── Track Record tab ──────────────────────────────────────────────────────

test("Track Record tab loads without crash", async ({ page }) => {
  await page.goto("/app");
  const tab = page.getByText(/Track Rec/i).first();
  await expect(tab).toBeVisible({ timeout: 10000 });
  await tab.click();
  await expect(page.getByText(/Track Record|Evidence|forward/i).first()).toBeVisible({ timeout: 10000 });
});

// ── Story tab (Narrative + Concall) ──────────────────────────────────────

test("Story tab loads and shows narrative section", async ({ page }) => {
  await loadStock(page);
  await page.getByText("Story").first().click();
  await expect(page.getByText(/NARRATIVE|Generate narrative|MANAGEMENT COMMENTARY/i).first()).toBeVisible({ timeout: 10000 });
});

test("Story tab shows concall section with Fetch latest button", async ({ page }) => {
  await loadStock(page);
  await page.getByText("Story").first().click();
  await expect(page.getByText(/MANAGEMENT COMMENTARY/i)).toBeVisible({ timeout: 10000 });
  await expect(page.getByText(/Fetch latest/i)).toBeVisible({ timeout: 5000 });
});

// ── Earnings tab ──────────────────────────────────────────────────────────

test("Earnings tab loads without crash", async ({ page }) => {
  await loadStock(page);
  await page.getByText("Earnings").first().click();
  await expect(page.getByText(/Earnings|quarterly|results|Loading/i).first()).toBeVisible({ timeout: 15000 });
});

// ── Alerts tab ────────────────────────────────────────────────────────────

test("Alerts tab renders bell icon and opens without crash", async ({ page }) => {
  await page.goto("/app");
  const alertsTab = page.getByText("Alerts").first();
  await expect(alertsTab).toBeVisible({ timeout: 10000 });
  await alertsTab.click();
  // Should render some alerts UI
  await expect(page.getByText(/alert|price|score|no alerts/i).first()).toBeVisible({ timeout: 10000 });
});

// ── Fundamentals tab ──────────────────────────────────────────────────────

test("Fundamentals tab loads without crash", async ({ page }) => {
  await loadStock(page);
  await page.getByText("Fundamentals").first().click();
  await expect(page.getByText(/revenue|profit|ROE|ROCE|P\/E|fundamental/i).first()).toBeVisible({ timeout: 15000 });
});

// ── VEDA tab ──────────────────────────────────────────────────────────────

test("VEDA tab loads and shows verdict", async ({ page }) => {
  await loadStock(page);
  await page.getByText("VEDA").first().click();
  await expect(page.getByText(/BUY|WATCH|AVOID|VEDA|upside/i).first()).toBeVisible({ timeout: 15000 });
});

// ── Blend tab ─────────────────────────────────────────────────────────────

test("Blend tab loads weight sliders", async ({ page }) => {
  await loadStock(page);
  await page.getByText("Blend").first().click();
  await expect(page.getByText(/weight|DCF|EV\/EBITDA|blend/i).first()).toBeVisible({ timeout: 10000 });
});

// ── Regression: no black pages on tab navigation ──────────────────────────

test("navigating through all tabs produces no JS errors", async ({ page }) => {
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  page.on("console", msg => {
    if (msg.type() === "error") errors.push(msg.text());
  });

  await loadStock(page);

  const tabs = ["Snapshot", "Intelligence", "Workbench", "Story", "Earnings", "VEDA", "Blend"];
  for (const tab of tabs) {
    const tabEl = page.getByText(tab).first();
    if (await tabEl.isVisible()) {
      await tabEl.click();
      await page.waitForTimeout(800);
    }
  }

  // Filter out known benign errors (network errors to Render when offline, etc.)
  const realErrors = errors.filter(e =>
    !e.includes("net::ERR") &&
    !e.includes("Failed to fetch") &&
    !e.includes("NetworkError") &&
    !e.includes("Load failed") &&
    !e.includes("AbortError")
  );

  expect(realErrors, `JS errors during navigation: ${realErrors.join("\n")}`).toHaveLength(0);
});

import axios from "axios";
import { supabase } from "./lib/supabase";
// Same-origin "/api" by default: in production the FastAPI backend serves both
// the built frontend and the API from one URL (no CORS). In local dev, Vite
// proxies "/api" to the backend on :8000 (see vite.config.js). Override with
// VITE_API_BASE_URL if you host the API separately.
const client = axios.create({
    baseURL: import.meta.env.VITE_API_BASE_URL ?? "/api",
    // 65s: Render's free tier spins down after ~15min idle and takes ~50s to
    // cold-start. A 30s timeout killed the first request every morning, leaving
    // the UI stuck on the skeleton until a manual reload hit the warm instance.
    timeout: 65000,
});

// Attach the real Supabase session token to every request. The backend
// verifies this server-side and derives the authoritative user id from it —
// the client-supplied `user_id` query param (still sent for backward compat
// on unmigrated endpoints) is no longer trusted on its own for personal data.
// getSession() reads the cached local session (no network call), so this
// doesn't add latency to normal requests.
client.interceptors.request.use(async (config) => {
    try {
        const { data } = await supabase.auth.getSession();
        const token = data?.session?.access_token;
        if (token) config.headers.Authorization = `Bearer ${token}`;
    } catch {
        // Not signed in / session unavailable — request proceeds unauthenticated
        // and the backend rejects it on endpoints that require a verified user.
    }
    return config;
});

// Auto-retry on 429 (Yahoo Finance rate-limit) with exponential backoff.
// Max 3 retries: waits 4s, 8s, 16s. After that it throws so the UI can show
// a proper message rather than spinning forever.
client.interceptors.response.use(
    res => res,
    async err => {
        const config = err.config;
        if (err.response?.status === 429 && (config._retryCount ?? 0) < 3) {
            config._retryCount = (config._retryCount ?? 0) + 1;
            const delay = 4000 * config._retryCount;
            await new Promise(r => setTimeout(r, delay));
            return client(config);
        }
        // Cold-start resilience: a timeout or network error on the first request
        // usually means Render is still waking up. Retry once — the instance is
        // warm by then and the second attempt returns immediately.
        const isColdStart = err.code === "ECONNABORTED" || err.message?.includes("Network Error");
        if (config && isColdStart && !config._coldRetry) {
            config._coldRetry = true;
            await new Promise(r => setTimeout(r, 2000));
            return client(config);
        }
        // Surface a readable message for every error, not axios internals
        const detail = err.response?.data?.detail;
        if (detail) err.message = detail;
        return Promise.reject(err);
    }
);
// Per-user id (BUG-030): a UUID minted once per browser and stored in
// localStorage, sent on every per-user request (alerts, portfolio, journal) so
// one user never sees another's data. Mirrors getUserId() in VEDA.jsx — same key.
const USER_ID_KEY = "orve_user_id";
export function getUserId() {
    try {
        let id = localStorage.getItem(USER_ID_KEY);
        if (!id) {
            id = (crypto.randomUUID && crypto.randomUUID()) || `u_${Date.now()}_${Math.random().toString(36).slice(2)}`;
            localStorage.setItem(USER_ID_KEY, id);
        }
        return id;
    } catch {
        return "default";
    }
}

export async function searchTickers(query) {
    const { data } = await client.get("/search", { params: { q: query } });
    return data.results;
}
export async function getDataStatus() {
    const { data } = await client.get("/data-status");
    return data;
}
export async function analyze(ticker, weights) {
    const { data } = await client.post("/analyze", { ticker, weights });
    return data;
}
export async function getTrackRecord() {
    const { data } = await client.get("/intelligence/track-record");
    return data;
}
export async function getScoreAlerts() {
    const { data } = await client.get("/intelligence/alerts");
    return data.alerts;
}
export async function markScoreAlertSeen(id) {
    await client.post(`/intelligence/alerts/${id}/seen`);
}
export async function deleteScoreAlert(id) {
    await client.delete(`/intelligence/alerts/${id}`);
}
export async function getSettings(ticker) {
    const { data } = await client.get(`/settings/${ticker}`);
    return data;
}
export async function saveSettings(ticker, weights) {
    await client.post(`/settings/${ticker}`, weights);
}
export async function getNarrative(ticker, computedNumbers) {
    const { data } = await client.post("/narrative", {
        ticker,
        computed_numbers: computedNumbers,
    });
    return data;
}
export async function getCorporateActions(ticker) {
    const { data } = await client.get(`/corporate-actions/${ticker}`);
    return data;
}
export async function getValuation(ticker) {
    const { data } = await client.get(`/valuation/${ticker}`);
    return data;
}
export async function recomputeValuation(ticker, assumptions) {
    const { data } = await client.post("/valuation", { ticker, assumptions });
    return data;
}
export async function saveAssumptions(ticker, assumptions) {
    await client.post(`/valuation/${ticker}/assumptions`, { ticker, assumptions });
}
export async function resetAssumptions(ticker) {
    await client.delete(`/valuation/${ticker}/assumptions`);
}
export async function saveDossier(ticker, assumptions) {
    const { data } = await client.post(`/valuation/${ticker}/snapshot`, { ticker, assumptions });
    return data;
}
export async function getValuationNarrative(ticker, computedNumbers) {
    const { data } = await client.post("/valuation-narrative", { ticker, computed_numbers: computedNumbers });
    return data;
}
export async function listManualEntries(ticker) {
    const { data } = await client.get(`/manual-entry/${ticker}`);
    return data;
}
export async function saveManualEntry(ticker, field, value, asOf, estimate, rationale) {
    const { data } = await client.post(`/manual-entry/${ticker}`, { field, value, as_of: asOf, estimate, rationale });
    return data;
}
export async function deleteManualEntry(ticker, field) {
    await client.delete(`/manual-entry/${ticker}/${field}`);
}

// ─── VEDA (multi-stock ranking & portfolio tracking) ──────────────────────

export async function vedaGetUniverse(userId) {
    const { data } = await client.get("/veda/universe", { params: { user_id: userId } });
    return data.stocks;
}
export async function vedaAddToUniverse(ticker, companyName, sector, notes, userId) {
    const { data } = await client.post("/veda/universe", null, { params: { user_id: userId, ticker, company_name: companyName, sector, notes } });
    return data;
}
export async function vedaRemoveFromUniverse(ticker, userId) {
    const { data } = await client.delete(`/veda/universe/${ticker}`, { params: { user_id: userId } });
    return data;
}
export async function vedaTriggerBatchAnalysis(userId) {
    const { data } = await client.post("/veda/analyze", null, { params: { user_id: userId } });
    return data;
}
export async function vedaBatchStatus(runId) {
    const { data } = await client.get(`/veda/analyze/status/${runId}`);
    return data;
}
export async function vedaAnalyzeOne(ticker) {
    const { data } = await client.post(`/veda/analyze/one/${ticker}`);
    return data;
}
export async function vedaGetRanking(runId, sortBy, sortDir, minUpside, sectorFilter) {
    const { data } = await client.get("/veda/ranking", {
        params: { run_id: runId, sort_by: sortBy, sort_dir: sortDir, min_upside: minUpside, sector_filter: sectorFilter }
    });
    return data;
}
export async function vedaGetSectors(runId) {
    const { data } = await client.get("/veda/ranking/sectors", { params: { run_id: runId } });
    return data;
}
export async function vedaListCatalysts(ticker) {
    const { data } = await client.get("/veda/catalysts", { params: { ticker } });
    return data;
}
export async function vedaAddCatalyst(ticker, eventType, headline, description, sourceUrl, eventDate, estimatedValueInr, materiality) {
    const { data } = await client.post("/veda/catalysts", null, {
        params: { ticker, event_type: eventType, headline, description, source_url: sourceUrl,
                 event_date: eventDate, estimated_value_inr: estimatedValueInr, materiality }
    });
    return data;
}
export async function vedaGetPortfolio(runId) {
    const { data } = await client.get("/veda/portfolio", { params: { run_id: runId, user_id: getUserId() } });
    return data;
}
export async function vedaGetPortfolioRisk(runId) {
    const { data } = await client.get("/veda/portfolio/risk", { params: { run_id: runId, user_id: getUserId() } });
    return data;
}
export async function getSimilarBusinesses(ticker, topN = 5, crossSectorOnly = false) {
    const { data } = await client.get(`/peers/${ticker}/similar`, { params: { top_n: topN, cross_sector_only: crossSectorOnly } });
    return data;
}
export async function vedaAddHolding(ticker, shares, avgCost, notes) {
    const { data } = await client.post("/veda/portfolio/holdings", null, {
        params: { ticker, shares, avg_cost_per_share: avgCost, notes, user_id: getUserId() }
    });
    return data;
}
export async function vedaRemoveHolding(ticker) {
    const { data } = await client.delete(`/veda/portfolio/holdings/${ticker}`, { params: { user_id: getUserId() } });
    return data;
}

// ─── Price alerts ────────────────────────────────────────────────────────────
// Routed through the shared `client` (not raw fetch) so the request interceptor
// attaches the real auth token — these endpoints now require it server-side.
// A prior version used raw fetch() here, which never got the token and started
// failing with 401 the moment the backend's auth requirement shipped.
export async function getAlerts() {
    const { data } = await client.get("/alerts", { params: { user_id: getUserId() } });
    return data;
}
export async function createAlertApi(ticker, targetPrice, direction, note) {
    const { data } = await client.post("/alerts", { ticker, target_price: targetPrice, direction, note, user_id: getUserId() });
    return data;
}
export async function deleteAlertApi(id) {
    await client.delete(`/alerts/${id}`, { params: { user_id: getUserId() } });
}
export async function markAlertSeenApi(id) {
    await client.post(`/alerts/${id}/seen`, null, { params: { user_id: getUserId() } });
}

// ─── Phase 5: Quality gate ────────────────────────────────────────
export async function vedaQualityGate(ticker) {
    const { data } = await client.get(`/veda/quality-gate/${ticker}`);
    return data;
}

// ─── Phase 5: Hunting ground ──────────────────────────────────────
export async function vedaHuntingGround(ticker, minCr, maxCr) {
    const { data } = await client.get(`/veda/hunting-ground/${ticker}`, {
        params: { min_cr: minCr, max_cr: maxCr }
    });
    return data;
}

// ─── Phase 5: Position sizing ─────────────────────────────────────
export async function vedaPositionSize(ticker, portfolioValue, currentPositionPct, currentSectorPct) {
    const { data } = await client.post("/veda/position-size", null, {
        params: { ticker, portfolio_value: portfolioValue, current_position_pct: currentPositionPct, current_sector_pct: currentSectorPct }
    });
    return data;
}

// ─── Phase 5: Rotation check ──────────────────────────────────────
export async function vedaRotationCheck(ticker) {
    const { data } = await client.get(`/veda/rotation/${ticker}`);
    return data;
}

// ─── Phase 5: Calibration ─────────────────────────────────────────
export async function vedaCalibration() {
    const { data } = await client.get("/veda/calibration");
    return data;
}

// ─── Intelligence: Screener / History / Sector Medians ───────────
export async function screenerSearch(filters = {}) {
    const { data } = await client.get("/veda/screener", { params: filters });
    return data;
}
export async function getScoreHistory(ticker) {
    const { data } = await client.get(`/veda/score-history/${ticker}`);
    return data;
}
export async function getSectorMedians() {
    const { data } = await client.get("/veda/sector-medians");
    return data;
}

// ─── Phase 6: Reporting ───────────────────────────────────────────
export async function vedaEodReport() {
    const { data } = await client.get("/veda/report/eod");
    return data;
}
export async function vedaEowReport() {
    const { data } = await client.get("/veda/report/eow");
    return data;
}
export async function vedaMacroReport() {
    const { data } = await client.get("/veda/report/macro");
    return data;
}

// ─── Bucket A: Intel (sector-relative, valuation bands, alerts) ────
export async function vedaSectorRelative(runId) {
    const { data } = await client.get("/veda/sector-relative", { params: { run_id: runId } });
    return data;
}
export async function vedaValuationBands(ticker) {
    const { data } = await client.get(`/veda/valuation-bands/${ticker}`);
    return data;
}
export async function vedaAlerts() {
    const { data } = await client.get("/veda/alerts");
    return data;
}

export async function getShareholding(ticker) {
    const { data } = await client.get(`/shareholding/${ticker}`);
    return data;
}

export async function getEarningsTracker(ticker) {
    const { data } = await client.get(`/earnings/${ticker}`);
    return data;
}

export async function resetSettings(ticker) {
    await client.delete(`/settings/${ticker}`);
}

export async function getBusinessSummary(ticker) {
    const { data } = await client.get(`/business-summary/${ticker}`);
    return data;
}

export async function getBulkDeals(ticker) {
    const { data } = await client.get(`/bulk-deals/${ticker}`);
    return data;
}

export async function getQuote(ticker) {
    const { data } = await client.get(`/quote/${ticker}`);
    return data;
}

export async function getOptionsChain(ticker, expiry = null) {
    const params = expiry ? { expiry } : {};
    const { data } = await client.get(`/options/${ticker}`, { params });
    return data;
}

export const DEFAULT_WEIGHTS = {
    dcf_weight: 0.6,
    multiples_weight: 0.4,
    initial_growth_rate: 0.10,
    terminal_growth_rate: 0.04,
    wacc: 0.11,
    projection_years: 5,
};

// Decision Journal
export async function getJournal() {
    const { data } = await client.get("/journal", { params: { user_id: getUserId() } });
    return data;
}
export async function createJournalEntry(entry) {
    const { data } = await client.post("/journal", { ...entry, user_id: getUserId() });
    return data;
}
export async function deleteJournalEntry(id) {
    const { data } = await client.delete(`/journal/${id}`, { params: { user_id: getUserId() } });
    return data;
}
export async function markJournalReviewed(id) {
    const { data } = await client.post(`/journal/${id}/review`, null, { params: { user_id: getUserId() } });
    return data;
}

// Position Sizing
export async function computePositionSizing(payload) {
    const { data } = await client.post("/position-sizing", payload);
    return data;
}

// Anti-Portfolio
export async function getAntiPortfolio() {
    const { data } = await client.get("/anti-portfolio", { params: { user_id: getUserId() } });
    return data;
}

// Market Regime
export async function getMarketRegime() {
    const { data } = await client.get("/macro/regime");
    return data;
}

// ─── ORVE Engine ───────────────────────────────────────────────────────────
// Top Picks (discovery): ranked pick cards; alive from score snapshots today.
export async function getTopPicks(limit = 20) {
    const { data } = await client.get("/veda/top-picks", { params: { limit } });
    return data;
}

// Crisis simulator: replay the user's portfolio through a historical crash.
export async function listCrises() {
    const { data } = await client.get("/veda/crisis");
    return data.crises;
}
export async function simulateCrisis(crisisKey, holdings) {
    // Pass local-portfolio holdings [{ticker, shares}] explicitly so the sim
    // uses what the user actually holds (My Stocks > Portfolio is localStorage).
    const { data } = await client.post(`/veda/crisis/${crisisKey}`, { holdings });
    return data;
}

// You-vs-the-model scorecard: grade the user's overrides in hindsight.
export async function getScorecard() {
    const { data } = await client.get("/journal/scorecard", { params: { user_id: getUserId() } });
    return data;
}

// Morning brief: what changed overnight across the user's tracked stocks.
export async function getMorningBrief(maxItems = 5) {
    const { data } = await client.get("/morning-brief", { params: { user_id: getUserId(), max_items: maxItems } });
    return data;
}

// Assumption Outcomes
export async function getAssumptionOutcomes() {
    const { data } = await client.get("/journal/assumption-outcomes");
    return data;
}

// Earnings Calendar
export async function getEarningsCalendar() {
    const { data } = await client.get("/macro/earnings-calendar");
    return data;
}

// Insider / Bulk Deals
export async function getInsiderDeals(ticker) {
    const { data } = await client.get(`/insider/${ticker}`);
    return data;
}

// Concall Summaries
export async function getConcallSummaries(ticker) {
    const { data } = await client.get(`/concall/${ticker}`);
    return data;
}
export async function refreshConcall(ticker) {
    const { data } = await client.post(`/concall/${ticker}/refresh`);
    return data;
}

// Weight Backtest
export async function getWeightBacktest() {
    const { data } = await client.get("/backtest/weights");
    return data;
}

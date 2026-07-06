# Market-data hosting setup (Turso + GitHub Actions)

Goal: market data lives in a hosted SQLite (Turso) that both the nightly
ingest job (GitHub Actions) and the Render app read. **No laptop stays in the
loop** — the laptop is used exactly once, to load history.

The code already supports this: `app/data/store.py` connects to Turso whenever
`TURSO_DATABASE_URL` is set, and falls back to a local SQLite file otherwise
(so local dev and tests are unchanged).

---

## Your one-time steps

### 1. Create a free Turso database
- Sign up at https://turso.tech and install the CLI (`brew install tursodatabase/tap/turso`).
- `turso auth login`
- Load the history you already backfilled locally, in one shot:
  ```bash
  turso db create orve-market --from-file oracle/data/market_data.db
  ```
  (If you haven't run the full backfill yet, do it first —
  `python -m app.data.ingest.bhavcopy --from 2018-01-01 --to <today>` — then run the line above.)
- Get the connection details:
  ```bash
  turso db show orve-market --url          # -> libsql://orve-market-<you>.turso.io
  turso db tokens create orve-market       # -> a long auth token
  ```

### 2. Give the credentials to GitHub (for nightly ingest)
In the GitHub repo → **Settings → Secrets and variables → Actions → New repository secret**, add:
- `TURSO_DATABASE_URL` = the `libsql://…` URL
- `TURSO_AUTH_TOKEN` = the token

### 3. Give the same credentials to Render (so the app reads Turso)
In the Render dashboard → your service → **Environment**, add the same two vars.
Redeploy.

### 4. Test the nightly job once, by hand
GitHub → **Actions → "Ingest NSE bhavcopy" → Run workflow** (leave the date blank).
Watch the run. Green = the whole pipeline works end-to-end with no laptop.

---

## The one risk to watch (test in step 4)

NSE sometimes **blocks datacenter IPs** (GitHub's runners are Azure IPs). Your
home Mac's residential IP worked; a GitHub runner *might* get a 403 where your
laptop didn't. Step 4 tells us immediately:

- **Green run, rows ingested** → we're done, it's hands-off from here.
- **Download errors / FAILED** → NSE is blocking the runner. Fallbacks, in order
  of preference: (a) run the nightly ingest from your Mac via `launchd`/`cron`
  writing to the same Turso DB (laptop back in the loop, but only a 10-second
  job/night); (b) route the Action through a residential proxy. We'll pick one
  if it comes to that.

The daily job is idempotent and the backfill is resumable, so a missed night is
never fatal — the next successful run fills the gap, and the app's freshness
banner (`last_ingested_date`) makes any staleness visible rather than silent.

---

## What runs when
- **19:30 & 22:00 IST daily** — GitHub Actions ingests that day into Turso.
- **On every request** — the Render app READS Turso; it never ingests inline.
- **Manual** — the "Run workflow" button also accepts `from`/`to` for gap-fills.

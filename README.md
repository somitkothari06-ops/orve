# ORVE

ORVE is a research terminal for Indian equities. It lets you inspect the assumptions behind a stock valuation, change them and compare the result with other companies in a watchlist.

[Open the terminal](https://orve-five.vercel.app/app) · [View the landing page](https://orve-five.vercel.app/) · [Explore the API routes](oracle/backend/app/api/routes.py)

## Try a valuation

1. Search for a company such as Infosys (`INFY.NS`) and open its snapshot.
2. In the valuation workbench, change a growth assumption or the weight assigned to cash flow versus comparable companies. Check how the estimated range moves.
3. Open the narrative and compare the written explanation with the figures in the workbench. The interface flags figures it cannot match to the inputs.

The frontend runs on Vercel. The API runs separately on Render and may take time to start. Saved portfolios, alerts and journal entries require sign-in.

## How the analysis works

**Single company.** The React interface sends a ticker and assumptions to the Python backend. FastAPI returns the valuation range, individual estimates and data behind the result. The user can inspect each estimate before choosing how to weight it.

**Watchlist.** The [batch worker](oracle/backend/app/api/routes_veda.py) processes the stocks in a watchlist and stores a ranking snapshot for each successful analysis. The frontend polls a status endpoint for the current ticker and progress.

**AI explanations.** Python calculates the figures. An [LLM request](oracle/backend/app/narrative/generate.py) supplies those figures to the model for a written explanation. The [numeric check](oracle/backend/app/narrative/guard.py) compares numbers in the response with the inputs, allowing 0.5% relative error for rounding. It skips years and certain small integers. The check can catch an invented percentage. It can still miss a valid percentage assigned to the wrong metric.

For example, the [test suite](oracle/backend/tests/test_guard.py) supplies a fair value of ₹1,459. The model repeats that value and adds an unsupported 27.3% revenue growth claim. The check flags **27.3** and accepts **1,459**.

## Run locally

Use Python 3.12, Node.js 22 and npm. Run these commands from the repository root in two terminals.

**API**

```sh
cd oracle/backend
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8000
```

**Web app**

```sh
cd oracle/frontend
npm ci
npm run dev
```

Open [the local terminal](http://localhost:3000/app) or [the API documentation](http://localhost:8000/docs). Vite forwards requests under `/api` to the local backend. Market data requests require network access.

The backend uses SQLite by default. To enable AI summaries, set `GROQ_API_KEY` in the backend environment before starting the API. To use another OpenAI-compatible endpoint, set `LLM_BASE_URL`, `LLM_MODEL` and `LLM_API_KEY_ENV` (the name of the environment variable that contains the key).

## Tests

From `oracle/backend` with the virtual environment active, run the targeted checks for generated figures and account isolation.

```sh
python -m pytest tests/test_guard.py tests/test_user_isolation.py -q
```

The [account tests](oracle/backend/tests/test_user_isolation.py) use two simulated users to check that each account sees only its own alerts, holdings and journal entries. They also check that one user cannot delete another user’s alert. Run `python -m pytest tests/ -q` for the full backend suite.

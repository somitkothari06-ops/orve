# Deploying ORVE (free, permanent public URL)

ORVE is one Docker image: the React frontend is built and served by the Python
(FastAPI) backend from a single URL. You deploy it on **Render**'s free tier.
You'll do this once; after that, every `git push` redeploys automatically.

There are two one-time signups (both free, no card needed): **GitHub** (stores
the code) and **Render** (runs it).

---

## Step 1 — Put the code on GitHub (private)

1. Create a free account at <https://github.com> if you don't have one.
2. Make a new **private** repo named `orve` (don't add a README — the project
   already has files). Copy the repo URL it shows you, e.g.
   `https://github.com/YOURNAME/orve.git`.
3. In a terminal, from this `oracle/` folder, run (replace the URL):

   ```bash
   git remote add origin https://github.com/YOURNAME/orve.git
   git push -u origin main
   ```

   If it asks you to log in, follow the prompt (GitHub may open a browser).

> Your secrets are safe: `.env` and the broker research PDFs are gitignored, so
> they never get uploaded.

## Step 2 — Deploy on Render

1. Create a free account at <https://render.com> and choose **"Sign in with
   GitHub"** so Render can see your repo.
2. Click **New → Blueprint**. Pick your `orve` repo. Render finds `render.yaml`
   and shows one service called **orve**. Click **Apply**.
3. It will start building. **Before it finishes**, add your key:
   - Open the **orve** service → **Environment** → **Add Environment Variable**.
   - Key: `GROQ_API_KEY`  Value: your `gsk_...` key (the same one in your local
     `.env`). Save. (Get one free at <https://console.groq.com/keys>.)
4. Wait for the build to go **Live** (first build ~5 min). Render gives you a
   URL like `https://orve.onrender.com` — that's your public site. Share it.

## Updating the live site later

Just commit and push — Render redeploys on its own:

```bash
git add -A && git commit -m "..."   # your change
git push
```

---

## Good to know (free tier)

- **Sleeps when idle.** After ~15 min of no visitors the service spins down; the
  next visit takes ~30–60s to wake. That's normal on the free plan.
- **The database resets on redeploy.** Saved assumption sets / snapshots live in
  a local SQLite file that isn't persisted on the free plan — fine for a demo.
  (Add a Render "Disk" or a hosted Postgres later if you want them to stick.)
- **Your Groq key stays secret** — it lives only in Render's Environment, never
  in the code.

## Running it locally (unchanged)

```bash
cd backend && uvicorn app.main:app --reload --port 8000   # terminal 1
cd frontend && npm run dev                                # terminal 2 → localhost:3000
```

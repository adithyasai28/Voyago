# Flight Deals Tracker — Project Plan

> A self-hosted alternative to Zomunk: daily flight deal discovery from 6 major Indian airports, scored by LLM and rules, served via a React + FastAPI web app.

---

## What We're Building

A fully automated flight deals tracker that:
- Pulls cheap flight data daily from Google Flights (via SerpAPI) for the next 6 months
- Scores deals using both an LLM (DeepSeek/Ollama) and rule-based logic
- Serves results through a two-tab React UI hosted on Render's free tier
- Requires zero recurring cost beyond SerpAPI's free 250 calls/month

---

## Key Decisions Made

### Data Source — SerpAPI (Free Tier)
- **Primary call:** `google_travel_explore` engine — one call per airport, returns cheap destinations automatically. No need to specify arrival.
- **6 airports:** HYD, BOM, DEL, MAA, BLR, CCU
- **Daily cost:** 6 API calls/day → ~180/month, well within the **250 calls/month free tier**
- **~70 credits headroom** for ad-hoc testing and selective deep-dives via `google_flights_api` on interesting routes
- Amadeus, Kiwi, and Skyscanner are all **excluded** — paid/no free tier

### Scope
- **International:** all destinations
- **Domestic:** Northeast India only (GAU, IXB, IXS, IXU, DMU as arrival airports)
- **Time horizon:** deals available in the next 6 months, updated daily

### LLM Scoring — Flexible Endpoint
- Supports **DeepSeek API** (production, ~$0.001/1K tokens), **Ollama** (local, free), or any OpenAI-compatible endpoint
- Switching is a single `.env` change — no code changes needed
- All three use the same `/v1/chat/completions` interface

### Rule-Based Scoring (Tab 2)
Pure Python, no LLM required. Flags a deal if:
- Price ≤ 60% of 30-day rolling median for that route
- Layover ≤ 8 hours
- No self-transfers (single booking reference only)
- Airline is on a trusted whitelist

### Frontend — React (Vite) + FastAPI, Single Service
- **No Next.js** — avoids SSR security surface
- Vite builds React to `dist/`, FastAPI serves it as static files
- Same-origin API calls (`/api/deals`) — no CORS config needed in production
- Local dev: Vite proxy forwards `/api/*` to FastAPI

### Hosting — Render Free Tier
- Single web service: FastAPI + bundled React build
- Free Postgres (1 GB, no expiry, no credit card)
- Render Cron Job (free) triggers daily ingestion
- **UptimeRobot** (free, 5-min pings) keeps the service awake — Render free tier sleeps after 15 min of inactivity
- SQLite locally, Postgres in production — switched via `DATABASE_URL` env var

---

## Architecture

```
[SerpAPI - Google Travel Explore]
        ↓ (6 calls/day, 6am IST cron)
[scraper.py]  →  raw fare data
        ↓
[scorer_llm.py]     [scorer_rules.py]
  DeepSeek/Ollama     % below median
  deal summary        airline/layover
        ↓                   ↓
         [Postgres / SQLite DB]
                 ↓
          [FastAPI /api/*]
                 ↓
       [React SPA - two tabs]
         Tab 1: LLM Scores
         Tab 2: Rule Scores
```

---

## Project Structure

```
flight-deals/
├── backend/
│   ├── main.py              # FastAPI app, mounts React build, API routes
│   ├── config.py            # Env vars: airports, LLM endpoint, DB URL
│   ├── scraper.py           # SerpAPI: google_travel_explore + google_flights
│   ├── scorer_llm.py        # LLM scoring (flexible endpoint)
│   ├── scorer_rules.py      # Rule-based scoring
│   ├── scheduler.py         # APScheduler daily job (6am IST)
│   └── db.py                # SQLAlchemy models, Postgres/SQLite switch
├── frontend/
│   ├── src/
│   │   ├── App.jsx           # Two-tab layout
│   │   ├── components/
│   │   │   ├── DealCard.jsx  # Single deal display
│   │   │   ├── Filters.jsx   # Airport, month, region filters
│   │   │   └── ScoreTab.jsx  # Shared tab component for both scorers
│   │   └── api.js            # fetch wrappers for /api/*
│   ├── vite.config.js        # Proxy /api → FastAPI in dev
│   └── dist/                 # Built output, served by FastAPI
├── .env.example
├── render.yaml               # Render deployment (web service + cron)
└── README.md
```

---

## Environment Config (`.env`)

```env
# Data
SERPAPI_KEY=your_key_here

# LLM — swap freely between providers
LLM_PROVIDER=deepseek           # deepseek | ollama | openai
LLM_API_URL=https://api.deepseek.com/v1
LLM_MODEL=deepseek-chat
LLM_API_KEY=sk-...              # leave blank for Ollama

# Database
DATABASE_URL=sqlite:///./deals.db          # local
# DATABASE_URL=postgresql://...            # production (Render injects this)

# App
CRON_HOUR=6                     # IST daily run time
```

---

## Data Model (simplified)

```
routes          → origin, destination, region (intl/domestic-NE)
raw_fares       → route_id, price, airline, layover_mins, outbound_date, scraped_at
price_history   → route_id, median_30d, updated_at
deals_llm       → raw_fare_id, score (1–10), summary, verdict, scored_at
deals_rules     → raw_fare_id, score (0/1), flags[], scored_at
```

---

## Build Plan

### Phase 1 — Data pipeline (local)
- [ ] Set up project structure and `.env`
- [ ] Build `scraper.py` — SerpAPI `google_travel_explore` for all 6 airports
- [ ] Build `db.py` — SQLAlchemy models with SQLite locally
- [ ] Verify data quality, check what SerpAPI returns per airport

### Phase 2 — Scoring
- [ ] Build `scorer_rules.py` — median baseline + filters
- [ ] Build `scorer_llm.py` — flexible endpoint, prompt design
- [ ] Test both scorers on a batch of scraped deals
- [ ] Compare LLM vs rule output, tune prompt and thresholds

### Phase 3 — API + Scheduler
- [ ] Build FastAPI routes: `GET /api/deals`, `GET /api/deals/rules`, `POST /api/ingest`
- [ ] Add APScheduler daily job in `scheduler.py`
- [ ] Test full pipeline end-to-end locally

### Phase 4 — Frontend
- [ ] Scaffold Vite React app
- [ ] Build `DealCard`, `Filters`, `ScoreTab` components
- [ ] Wire up two tabs (LLM scored vs rule scored)
- [ ] Configure Vite dev proxy for local API calls
- [ ] `vite build` → FastAPI serves `dist/`

### Phase 5 — Deploy to Render
- [ ] Write `render.yaml` (web service + cron job + Postgres)
- [ ] Set all env vars in Render dashboard
- [ ] Deploy, verify cron fires at 6am IST
- [ ] Set up UptimeRobot to ping the service every 5 min

---

## Cost Summary

| Item | Cost |
|---|---|
| SerpAPI | Free (180/250 calls/month used) |
| DeepSeek API | ~$2–3/month at daily cron scale |
| Ollama (local mode) | Free (uses your GPU) |
| Render web service | Free |
| Render Postgres | Free (1 GB) |
| Render Cron Job | Free |
| UptimeRobot | Free |
| **Total (hosted mode)** | **~$2–3/month** |
| **Total (local LLM mode)** | **$0/month** |

---

## Constraints & Known Tradeoffs

- **SerpAPI `google_travel_explore`** returns Google's curated cheap deals, not exhaustive route coverage. Some niche routes may not appear. Acceptable for a deal-discovery tool.
- **Render free tier sleeps** — mitigated by UptimeRobot, but cold starts (~30s) are possible if UptimeRobot misses a ping window.
- **LLM scoring latency** — scoring 50–100 deals/day via DeepSeek takes a few seconds per deal. Run async or batch. Not a user-facing concern since scoring happens in the background cron job.
- **Price history baseline** — the 30-day median (used in rule scoring) won't be meaningful for the first 30 days. Initial deals during warmup period will use a static fallback threshold.
- **No user auth** — this is a personal tool. If opened to others later, add a simple API key header check.
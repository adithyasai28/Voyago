# ✈️ FlightDeals Tracker

> **AI-powered flight deal hunter for Indian airports.**  
> Scrapes real fares via SerpAPI → scores them with rule-based logic + a local LLM (`codegemma:7b` via Ollama) → surfaces the best deals in a React dashboard. Every LLM call is traced automatically in **Langfuse**.

---

## 📸 What it does

FlightDeals Tracker monitors **6 major Indian airports** (HYD, BOM, DEL, MAA, BLR, CCU) and searches for the cheapest international and domestic (North-East India) flights to a set of destinations you choose. It then applies two complementary scoring layers:

| Layer | Method | Speed | Nuance |
|---|---|---|---|
| **Rule-based** | Price vs 30-day median, layover time, trusted airline whitelist | Instant | Low |
| **AI scoring** | Local LLM (`codegemma:7b`) judges the deal with full context | ~2–5s per fare | High |

Both scores are shown in the UI, switchable via tabs.

---

## 🗺️ Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                        React Frontend (Vite)                     │
│   CountryPicker modal → filters → DealCard grid                  │
│   "Book on Google Flights" link per deal                         │
└────────────────┬────────────────────────────────────────────────┘
                 │ HTTP (REST)
┌────────────────▼────────────────────────────────────────────────┐
│                   FastAPI Backend (Python)                        │
│                                                                   │
│  GET /api/countries   → country picker list                       │
│  POST /api/ingest     → trigger pipeline (optional country filter)│
│  GET /api/deals       → LLM-scored deals                         │
│  GET /api/deals/rules → Rule-scored deals                        │
│  GET /api/health      → status                                    │
└──────┬──────────────────────────┬───────────────────────────────┘
       │                          │
┌──────▼──────┐          ┌────────▼────────┐
│  SerpAPI    │          │  Ollama (local) │ ◄── Langfuse tracing
│ google_     │          │  codegemma:7b   │     (OpenAI drop-in)
│ flights     │          └─────────────────┘
└──────┬──────┘
       │ fares
┌──────▼──────────────────────────────────────────────────────────┐
│              SQLite (dev) / PostgreSQL (production)              │
│  tables: routes · raw_fares · price_history · deals_llm ·        │
│          deals_rules                                              │
└──────────────────────────────────────────────────────────────────┘
```

---

## 🔄 Pipeline Workflow

Every time you click **🔄 Refresh Deals** (or the daily cron fires):

```
1. CountryPicker modal  →  user picks destination countries
         │
         ▼
2. POST /api/ingest?countries=Thailand,UAE,...
         │
         ▼
3. scraper.py
   For each origin airport (HYD/BOM/DEL/MAA/BLR/CCU):
     For each selected destination airport:
       For 3 outbound dates (bi-weekly, next 6 months):
         → SerpAPI google_flights (round-trip search)
         → Store fares + Google Flights book URL in SQLite
         │
         ▼
4. scorer_rules.py
   For each new (unscored) fare:
     ✓ Price ≤ 60% of 30-day rolling median?
     ✓ Layover ≤ 8 hours?
     ✓ Airline on trusted whitelist?
     → Score: 1 (deal) or 0 (skip)
         │
         ▼
5. scorer_llm.py
   For each new fare (max 50 per run):
     → langfuse.openai drop-in → Ollama → codegemma:7b
     → Returns: { score: 1-10, summary: "...", verdict: great|good|average|skip }
     → Auto-traced in Langfuse dashboard
         │
         ▼
6. Frontend polls /api/deals and /api/deals/rules
   → Shows scored deal cards with "Book on Google Flights" links
```

---

## 🏗️ Project Structure

```
flight-deals/
├── backend/
│   ├── main.py          # FastAPI app — all API routes
│   ├── config.py        # All env-driven config + country→airport map
│   ├── db.py            # SQLAlchemy models + auto-migration on startup
│   ├── scraper.py       # SerpAPI google_flights fetcher
│   ├── scorer_rules.py  # Rule-based deal scorer (price/layover/airline)
│   ├── scorer_llm.py    # LLM scorer via Ollama OpenAI-compat endpoint
│   ├── scheduler.py     # APScheduler daily cron + run_pipeline()
│   └── tracing.py       # Langfuse init (sets env vars for drop-in)
│
├── frontend/
│   └── src/
│       ├── App.jsx                      # Main layout + tab switching
│       ├── api.js                       # Fetch wrappers for all endpoints
│       └── components/
│           ├── CountryPicker.jsx        # Destination selector modal
│           ├── CountryPicker.css        # Modal styles
│           ├── DealCard.jsx             # Individual deal card
│           ├── ScoreTab.jsx             # Tab content (deals list + filters)
│           └── Filters.jsx              # Airport / month / region filters
│
├── requirements.txt     # Python dependencies
├── setup.ps1            # One-shot venv + dep installer (Windows)
├── run_backend.ps1      # Dev server launcher (Windows)
├── render.yaml          # Render.com deployment config
└── .env                 # Local secrets (never commit this)
```

---

## ⚙️ Tech Stack

| Layer | Technology |
|---|---|
| **Frontend** | React 18 + Vite, Vanilla CSS, glassmorphism dark UI |
| **Backend** | FastAPI (Python 3.12), Uvicorn, APScheduler |
| **Database** | SQLAlchemy ORM — SQLite locally, PostgreSQL on Render |
| **Flight Data** | [SerpAPI](https://serpapi.com) `google_flights` engine |
| **LLM** | [Ollama](https://ollama.com) running `codegemma:7b` locally |
| **LLM Tracing** | [Langfuse](https://langfuse.com) via OpenAI drop-in wrapper |
| **Deployment** | [Render.com](https://render.com) (free tier) |

---

## 🚀 Local Setup

### Prerequisites

| Tool | Version | Purpose |
|---|---|---|
| Python | 3.12+ | Backend |
| Node.js | 18+ | Frontend |
| [Ollama](https://ollama.com) | Latest | Local LLM inference |
| [SerpAPI account](https://serpapi.com) | Free tier (100 searches/mo) | Flight data |

### 1. Clone and configure

```bash
git clone https://github.com/your-username/flight-deals.git
cd flight-deals
```

Copy and fill in the secrets:

```bash
cp .env.example .env   # or just edit .env directly
```

**Required `.env` keys:**

```env
# SerpAPI — get your key at serpapi.com
SERPAPI_KEY=your_serpapi_key_here

# Ollama — default points to localhost, change if running remotely
OLLAMA_MODEL=codegemma:7b
OLLAMA_HOST=http://localhost:11434

# Langfuse — OPTIONAL but recommended (free at cloud.langfuse.com)
# LANGFUSE_PUBLIC_KEY=pk-lf-...
# LANGFUSE_SECRET_KEY=sk-lf-...
# LANGFUSE_HOST=https://cloud.langfuse.com
```

### 2. Pull the LLM model

```bash
ollama pull codegemma:7b
```

> This downloads ~4 GB. Ollama must be running in the background (`ollama serve`).

### 3. Set up Python environment

**Windows (PowerShell):**
```powershell
.\setup.ps1
```

**Mac / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 4. Start the backend

**Windows:**
```powershell
.\.venv\Scripts\Activate.ps1
python -m uvicorn backend.main:app --reload --port 8000
```

**Mac / Linux:**
```bash
source .venv/bin/activate
uvicorn backend.main:app --reload --port 8000
```

API is now at **http://localhost:8000**

### 5. Start the frontend

```bash
cd frontend
npm install
npm run dev
```

UI is now at **http://localhost:5173**

---

## 🖥️ Using the App

### Finding Deals

1. Open **http://localhost:5173**
2. Click **🔄 Refresh Deals** in the top-right
3. A **country picker modal** appears — select which destination countries to search
   - Countries are grouped: 🌍 International vs 🇮🇳 Domestic (NE India)
   - All international countries are pre-selected by default
4. Click **🔍 Find Deals** — the pipeline runs in the background
5. Results appear in the cards within a few minutes

### Reading the Cards

| Element | Meaning |
|---|---|
| **Score badge** (1–10) | LLM rating — 8+ is a great deal |
| **Verdict chip** | 🔥 Great / ✈️ Good / 😐 Average / ❌ Skip |
| **Price** | Fare in USD (converted from SerpAPI response) |
| **Layover** | Total stopover time in minutes |
| **✨ Book on Google Flights** | Opens the actual Google Flights search for that route |

### Tabs

| Tab | Shows |
|---|---|
| 🤖 AI Scored | Deals scored by `codegemma:7b` — richer context, nuanced ratings |
| 📐 Rule Based | Deals that pass all 3 rule checks — fast, deterministic |

### Filters

Use the filter bar below the tabs to narrow by:
- **Origin airport** (HYD, BOM, DEL, MAA, BLR, CCU)
- **Month** (YYYY-MM)
- **Region** (International / NE India domestic)
- **Min score** (AI tab only)

---

## 🔌 API Reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Server status + Langfuse tracing state |
| `GET` | `/api/countries` | Country list for picker modal |
| `POST` | `/api/ingest` | Trigger pipeline. Optional: `?countries=Thailand,UAE` |
| `GET` | `/api/deals` | LLM-scored deals. Params: `airport`, `month`, `region`, `min_score` |
| `GET` | `/api/deals/rules` | Rule-scored deals. Params: `airport`, `month`, `region` |

**Example:**
```bash
# Trigger ingest for Thailand and UAE only
curl -X POST "http://localhost:8000/api/ingest?countries=Thailand,UAE"

# Get top AI deals from HYD, score ≥ 7
curl "http://localhost:8000/api/deals?airport=HYD&min_score=7"
```

---

## 📊 LLM Observability (Langfuse)

Every `codegemma:7b` call is automatically traced via Langfuse's **OpenAI drop-in** pointed at Ollama's OpenAI-compatible endpoint (`http://localhost:11434/v1`).

**Setup:**
1. Create a free account at [cloud.langfuse.com](https://cloud.langfuse.com)
2. Go to **Settings → API Keys** → create a new key pair
3. Add to `.env`:
   ```env
   LANGFUSE_PUBLIC_KEY=pk-lf-...
   LANGFUSE_SECRET_KEY=sk-lf-...
   LANGFUSE_HOST=https://cloud.langfuse.com
   ```
4. Restart the backend — traces appear immediately in the Langfuse dashboard

**What's captured per call:**
- Trace name: `score-flight-deal`
- Model: `codegemma:7b`
- Full prompt + response
- Fare metadata (route, price, airline, `fare_id`)
- Latency and token counts

> If no Langfuse keys are set, scoring still works — tracing is silently skipped.

---

## 🗃️ Database Schema

```sql
routes          -- origin/destination/region per unique route
raw_fares       -- scraped fare: price, airline, layover, date, book_url
price_history   -- 30-day rolling median per route (updated each pipeline run)
deals_llm       -- LLM score (1-10), summary, verdict per fare
deals_rules     -- Rule score (0/1), flags per fare
```

Auto-migration runs on every startup — no manual `ALTER TABLE` needed.

---

## 🌐 Deployment (Render.com)

The repo includes a `render.yaml` for one-click deploy:

1. Fork this repo
2. Connect to [render.com](https://render.com) → **New Blueprint**
3. Point it at your fork — Render reads `render.yaml` automatically
4. Set secrets in the Render dashboard:
   - `SERPAPI_KEY`
   - `LLM_API_KEY` (DeepSeek API key — used instead of local Ollama in production)
   - `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` (optional)

**Production vs local LLM:**

| Environment | LLM Provider | Model |
|---|---|---|
| Local dev | Ollama (local) | `codegemma:7b` |
| Render (production) | DeepSeek API | `deepseek-chat` |

Switch via `.env`: `LLM_PROVIDER=deepseek`

---

## 🛠️ Configuration Reference

All settings in `.env` / environment variables:

| Variable | Default | Description |
|---|---|---|
| `SERPAPI_KEY` | — | **Required.** SerpAPI key |
| `OLLAMA_MODEL` | `codegemma:7b` | Ollama model for local scoring |
| `OLLAMA_HOST` | `http://localhost:11434` | Ollama server URL |
| `LLM_PROVIDER` | `ollama` | `ollama` or `deepseek` |
| `LLM_API_URL` | DeepSeek endpoint | API URL for non-Ollama provider |
| `LLM_MODEL` | `deepseek-chat` | Model name for non-Ollama provider |
| `LLM_API_KEY` | — | API key for non-Ollama provider |
| `DATABASE_URL` | `sqlite:///./deals.db` | DB connection string |
| `CRON_HOUR` | `6` | Daily pipeline hour (IST) |
| `CRON_MINUTE` | `0` | Daily pipeline minute |
| `DEAL_PRICE_RATIO` | `0.60` | Price threshold (≤ 60% of median = deal) |
| `MAX_LAYOVER_MINS` | `480` | Max layover for rule scoring (8 hours) |
| `TRUSTED_AIRLINES` | IndiGo, Air India, … | Comma-separated airline whitelist |
| `LANGFUSE_PUBLIC_KEY` | — | Optional. Langfuse public key |
| `LANGFUSE_SECRET_KEY` | — | Optional. Langfuse secret key |
| `LANGFUSE_HOST` | `https://cloud.langfuse.com` | Langfuse instance URL |

---

## 🧠 How the LLM Scoring Works

The prompt sent to `codegemma:7b` for each fare:

```
You are a flight deal analyst. Evaluate this flight deal and return ONLY valid JSON.

Deal details:
  Route    : HYD → DXB
  Region   : international
  Price    : ₹12,500
  Airline  : IndiGo
  Layover  : 90 minutes
  Date     : 2026-08-15
  30-day median price: ₹22,000  (43% below median)

Rate this deal and respond with ONLY this JSON (no extra text):
{"score": <integer 1-10>, "summary": "<one sentence why>", "verdict": "<great|good|average|skip>"}
```

The model returns structured JSON which is parsed and stored. Responses that can't be parsed cleanly are still handled gracefully (regex fallback + error scoring).

---

## 🤝 Contributing

```bash
# Backend tests
python -m backend.scorer_rules --test
python -m backend.scorer_llm --test
python -m backend.scraper --airport HYD --dest DXB --date 2026-09-01

# Run pipeline once without the server
python -m backend.scheduler --run-once
```

---

## 📄 License

MIT

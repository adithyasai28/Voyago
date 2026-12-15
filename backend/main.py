"""
main.py — FastAPI app.

Routes:
  GET  /api/health          Health check
  GET  /api/countries       List of destination countries for the country picker
  POST /api/ingest          Trigger scrape + score pipeline (accepts ?countries=Thailand,UAE)
  GET  /api/deals           LLM-scored deals (sorted by score desc)
  GET  /api/deals/rules     Rule-scored deals

Query params for deal endpoints:
  airport=HYD               Filter by origin airport
  month=2026-08             Filter outbound month (YYYY-MM)
  region=international      Filter by region (international | domestic_ne)
  min_score=7               Min LLM score (deals endpoint only)

Static files:
  /* → serves React dist/ build
"""

import logging
import threading
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from backend.config import COUNTRY_DESTINATIONS
from backend.db import DealLLM, DealRules, RawFare, Route, get_db, init_db
from backend.tracing import init_langfuse, is_active as langfuse_active

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

app = FastAPI(title="Flight Deals Tracker", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Startup: DB init → Langfuse client warm-up → Scheduler
# ---------------------------------------------------------------------------
@app.on_event("startup")
def startup_event():
    # 1. Push Langfuse keys into env FIRST (before langfuse.openai is imported)
    init_langfuse()

    # 2. Init DB tables + migrations
    init_db()

    # 3. Start daily scheduler
    def _run_scheduler():
        try:
            from backend.scheduler import start_scheduler
            start_scheduler()
        except Exception as e:
            logger.error(f"Scheduler error: {e}")

    threading.Thread(target=_run_scheduler, daemon=True).start()
    logger.info("Flight Deals Tracker v2 started.")


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------
@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "langfuse_tracing": langfuse_active(),
    }


# ---------------------------------------------------------------------------
# Countries endpoint (drives the country-picker modal)
# ---------------------------------------------------------------------------
@app.get("/api/countries")
def get_countries():
    """Return the curated list of destination countries with metadata."""
    return [
        {
            "name": name,
            "emoji": meta["emoji"],
            "region": meta["region"],
            "airports": meta["airports"],
        }
        for name, meta in COUNTRY_DESTINATIONS.items()
    ]


# ---------------------------------------------------------------------------
# Ingest — trigger scrape + score pipeline
# ---------------------------------------------------------------------------
@app.post("/api/ingest")
def ingest(countries: Optional[str] = Query(None)):
    """
    Trigger full pipeline.
    Optional ?countries=Thailand,UAE  → only scrape those countries' airports.
    If omitted, scrapes ALL configured destinations.
    """
    selected_airports: Optional[list[str]] = None
    if countries:
        requested = [c.strip() for c in countries.split(",")]
        selected_airports = []
        for country in requested:
            meta = COUNTRY_DESTINATIONS.get(country)
            if meta:
                selected_airports.extend(meta["airports"])
        logger.info(f"[ingest] Country filter: {requested} → airports: {selected_airports}")

    def _run():
        from backend.scheduler import run_pipeline
        run_pipeline(destination_airports=selected_airports)

    threading.Thread(target=_run, daemon=True).start()
    return {
        "status": "pipeline started",
        "countries": countries or "all",
    }


# ---------------------------------------------------------------------------
# Deals — LLM scored
# ---------------------------------------------------------------------------
@app.get("/api/deals")
def get_llm_deals(
    airport: str | None = Query(None),
    month: str | None = Query(None),
    region: str | None = Query(None),
    min_score: int = Query(1),
    limit: int = Query(100),
    db: Session = Depends(get_db),
):
    q = (
        db.query(DealLLM, RawFare, Route)
        .join(RawFare, DealLLM.raw_fare_id == RawFare.id)
        .join(Route, RawFare.route_id == Route.id)
        .filter(DealLLM.score >= min_score)
    )
    if airport:
        q = q.filter(Route.origin == airport.upper())
    if month:
        q = q.filter(RawFare.outbound_date.like(f"{month}%"))
    if region:
        q = q.filter(Route.region == region)

    rows = q.order_by(DealLLM.score.desc()).limit(limit).all()

    return [
        {
            "id": deal.id,
            "origin": route.origin,
            "destination": route.destination,
            "region": route.region,
            "price": fare.price,
            "airline": fare.airline,
            "layover_mins": fare.layover_mins,
            "outbound_date": fare.outbound_date,
            "score": deal.score,
            "summary": deal.summary,
            "verdict": deal.verdict,
            "scored_at": deal.scored_at.isoformat(),
            "book_url": fare.book_url,
        }
        for deal, fare, route in rows
    ]


# ---------------------------------------------------------------------------
# Deals — rule scored
# ---------------------------------------------------------------------------
@app.get("/api/deals/rules")
def get_rule_deals(
    airport: str | None = Query(None),
    month: str | None = Query(None),
    region: str | None = Query(None),
    only_deals: bool = Query(True),
    limit: int = Query(100),
    db: Session = Depends(get_db),
):
    q = (
        db.query(DealRules, RawFare, Route)
        .join(RawFare, DealRules.raw_fare_id == RawFare.id)
        .join(Route, RawFare.route_id == Route.id)
    )
    if only_deals:
        q = q.filter(DealRules.score == 1)
    if airport:
        q = q.filter(Route.origin == airport.upper())
    if month:
        q = q.filter(RawFare.outbound_date.like(f"{month}%"))
    if region:
        q = q.filter(Route.region == region)

    rows = q.order_by(RawFare.price.asc()).limit(limit).all()

    return [
        {
            "id": deal.id,
            "origin": route.origin,
            "destination": route.destination,
            "region": route.region,
            "price": fare.price,
            "airline": fare.airline,
            "layover_mins": fare.layover_mins,
            "outbound_date": fare.outbound_date,
            "score": deal.score,
            "flags": deal.flags,
            "scored_at": deal.scored_at.isoformat(),
            "book_url": fare.book_url,
        }
        for deal, fare, route in rows
    ]


# ---------------------------------------------------------------------------
# Serve React build (AFTER all API routes)
# ---------------------------------------------------------------------------
DIST = Path(__file__).parent.parent / "frontend" / "dist"

if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        file = DIST / full_path
        if file.exists() and file.is_file():
            return FileResponse(file)
        return FileResponse(DIST / "index.html")

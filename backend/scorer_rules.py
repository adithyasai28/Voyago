"""
scorer_rules.py — Rule-based flight deal scorer. No LLM required.

A deal scores 1 if ALL of:
  1. Price ≤ 60% of 30-day rolling median for that route
  2. Layover ≤ 8 hours (480 minutes)
  3. Airline is on the trusted whitelist

Flags are stored as a JSON list so the UI can show why a deal scored.
"""

import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from backend.config import DEAL_PRICE_RATIO, MAX_LAYOVER_MINS, TRUSTED_AIRLINES
from backend.db import DealRules, PriceHistory, RawFare, SessionLocal, init_db

logger = logging.getLogger(__name__)

FALLBACK_MEDIAN = 8000.0   # ₹ used during warmup (first 30 days, no history yet)


# ---------------------------------------------------------------------------
# Score a single fare
# ---------------------------------------------------------------------------
def score_fare(fare: RawFare, db: Session) -> DealRules:
    flags: list[str] = []
    passes: list[bool] = []

    # 1. Price check
    ph = (
        db.query(PriceHistory)
        .filter_by(route_id=fare.route_id)
        .order_by(PriceHistory.updated_at.desc())
        .first()
    )
    median = ph.median_30d if ph else FALLBACK_MEDIAN
    if fare.price <= median * DEAL_PRICE_RATIO:
        flags.append("price_below_median")
        passes.append(True)
    else:
        passes.append(False)

    # 2. Layover check
    if fare.layover_mins <= MAX_LAYOVER_MINS:
        flags.append("short_layover")
        passes.append(True)
    else:
        passes.append(False)

    # 3. Airline check
    airline_clean = (fare.airline or "").strip().lower()
    if any(airline_clean == a.lower() for a in TRUSTED_AIRLINES):
        flags.append("trusted_airline")
        passes.append(True)
    else:
        passes.append(False)

    score = 1 if all(passes) else 0

    deal = DealRules(
        raw_fare_id=fare.id,
        score=score,
        flags=flags,
        scored_at=datetime.now(timezone.utc),
    )
    db.add(deal)
    db.commit()
    db.refresh(deal)
    logger.info(f"[scorer_rules] Fare {fare.id} → score={score}, flags={flags}")
    return deal


# ---------------------------------------------------------------------------
# Score all unscored fares
# ---------------------------------------------------------------------------
def score_new_fares() -> int:
    db = SessionLocal()
    scored = 0
    try:
        unscored = (
            db.query(RawFare)
            .outerjoin(DealRules, RawFare.id == DealRules.raw_fare_id)
            .filter(DealRules.id == None)
            .all()
        )
        logger.info(f"[scorer_rules] {len(unscored)} unscored fares to process")
        for fare in unscored:
            score_fare(fare, db)
            scored += 1
    finally:
        db.close()
    return scored


# ---------------------------------------------------------------------------
# Update 30-day rolling medians for all routes
# ---------------------------------------------------------------------------
def update_price_medians() -> None:
    """Recalculate rolling 30-day median for every route and upsert into price_history."""
    from sqlalchemy import func, text
    db = SessionLocal()
    try:
        # For each route, compute median of fares in last 30 days
        rows = db.execute(text("""
            SELECT route_id, price
            FROM raw_fares
            WHERE scraped_at >= datetime('now', '-30 days')
            ORDER BY route_id, price
        """)).fetchall()

        from collections import defaultdict
        by_route: dict[int, list[float]] = defaultdict(list)
        for route_id, price in rows:
            by_route[route_id].append(price)

        for route_id, prices in by_route.items():
            n = len(prices)
            mid = n // 2
            median = prices[mid] if n % 2 else (prices[mid - 1] + prices[mid]) / 2.0

            ph = db.query(PriceHistory).filter_by(route_id=route_id).first()
            if ph:
                ph.median_30d = median
                ph.updated_at = datetime.now(timezone.utc)
            else:
                ph = PriceHistory(
                    route_id=route_id,
                    median_30d=median,
                    updated_at=datetime.now(timezone.utc),
                )
                db.add(ph)

        db.commit()
        logger.info(f"[scorer_rules] Updated medians for {len(by_route)} routes")
    finally:
        db.close()


# ---------------------------------------------------------------------------
# CLI: python -m backend.scorer_rules --test
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import argparse

    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser()
    parser.add_argument("--test", action="store_true", help="Print config and exit")
    parser.add_argument("--medians", action="store_true", help="Update price medians only")
    args = parser.parse_args()

    if args.test:
        print("Rule-based scorer config:")
        print(f"  Deal price ratio  : ≤ {DEAL_PRICE_RATIO * 100:.0f}% of 30-day median")
        print(f"  Max layover       : {MAX_LAYOVER_MINS} minutes")
        print(f"  Trusted airlines  : {', '.join(TRUSTED_AIRLINES)}")
    elif args.medians:
        init_db()
        update_price_medians()
    else:
        init_db()
        n = score_new_fares()
        print(f"Scored {n} fares.")

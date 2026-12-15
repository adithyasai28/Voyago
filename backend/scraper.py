"""
scraper.py — Pull flight deals from SerpAPI using the google_flights engine.

Note: google_travel_explore returns empty results for Indian airports.
We use google_flights instead, searching known popular routes from each airport.

Strategy:
- For each origin airport, search a curated list of popular destinations
- One-way flights (type=2), flexible outbound dates
- Filters: International + Northeast India domestic routes
- Upserts into routes + raw_fares tables
"""

import logging
from datetime import datetime, timedelta, timezone

import requests
from sqlalchemy.orm import Session

from backend.config import AIRPORTS, DOMESTIC_NE_ARRIVALS, SERPAPI_KEY
from backend.db import RawFare, Route, SessionLocal, init_db

logger = logging.getLogger(__name__)

SERPAPI_URL = "https://serpapi.com/search"

# Popular international destinations from Indian airports
INTL_DESTINATIONS = [
    "DXB",   # Dubai
    "SIN",   # Singapore
    "BKK",   # Bangkok
    "KUL",   # Kuala Lumpur
    "LHR",   # London Heathrow
    "CDG",   # Paris
    "FRA",   # Frankfurt
    "AUH",   # Abu Dhabi
    "DOH",   # Doha
    "HKG",   # Hong Kong
    "NRT",   # Tokyo Narita
    "SYD",   # Sydney
    "JFK",   # New York JFK
    "ORD",   # Chicago
]

# Airports that serve Northeast India domestic routes
NE_AIRPORTS = DOMESTIC_NE_ARRIVALS  # GAU, IXB, IXS, IXU, DMU

# Outbound dates to check (next 3 months, bi-weekly)
def _get_search_dates() -> list[str]:
    dates = []
    base = datetime.now(timezone.utc)
    for weeks in range(2, 26, 2):   # every 2 weeks for 6 months
        d = base + timedelta(weeks=weeks)
        dates.append(d.strftime("%Y-%m-%d"))
    return dates


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _get_or_create_route(db: Session, origin: str, destination: str, region: str) -> Route:
    route = db.query(Route).filter_by(origin=origin, destination=destination).first()
    if not route:
        route = Route(origin=origin, destination=destination, region=region)
        db.add(route)
        db.flush()
    return route


def _fetch_flight(origin: str, destination: str, outbound_date: str) -> list[dict]:
    """Fetch flights for a specific route and date via google_flights (round-trip)."""
    # Return date 7 days after outbound (round-trip gets better results than one-way)
    outbound_dt = datetime.strptime(outbound_date, "%Y-%m-%d")
    return_date = (outbound_dt + timedelta(days=7)).strftime("%Y-%m-%d")

    params = {
        "engine": "google_flights",
        "departure_id": origin,
        "arrival_id": destination,
        "outbound_date": outbound_date,
        "return_date": return_date,
        "currency": "USD",
        "hl": "en",
        "api_key": SERPAPI_KEY,
    }
    try:
        resp = requests.get(SERPAPI_URL, params=params, timeout=20)
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        logger.error(f"[scraper] Request failed {origin}→{destination} {outbound_date}: {e}")
        return []

    # Build a clickable Google Flights URL from search metadata
    gf_url = data.get("search_metadata", {}).get("google_flights_url", "")

    fares = []
    for group in ("best_flights", "other_flights"):
        for result in data.get(group, []):
            legs = result.get("flights", [])
            if not legs:
                continue
            price = result.get("price")
            if not price:
                continue
            airline = legs[0].get("airline", "Unknown")
            total = result.get("total_duration", 0)
            fly_time = sum(leg.get("duration", 0) for leg in legs)
            layover_mins = max(0, total - fly_time)

            fares.append({
                "price": float(price),
                "airline": airline,
                "layover_mins": layover_mins,
                "outbound_date": outbound_date,
                "book_url": gf_url,
            })
    return fares


# ---------------------------------------------------------------------------
# Scrape a single airport
# ---------------------------------------------------------------------------
def scrape_airport(
    origin: str,
    db: Session,
    dry_run: bool = False,
    max_fetches: int | None = None,
    destination_filter: list[str] | None = None,
) -> tuple[list[dict], int]:
    """Scrape flight deals from one origin airport.

    Args:
        destination_filter: If set, only search these destination IATA codes.
                            Used by the country-picker feature.
    """
    saved = []
    dates = _get_search_dates()[:3]
    fetches = 0

    all_dests = INTL_DESTINATIONS + [d for d in NE_AIRPORTS if d != origin]
    destinations = [d for d in all_dests if destination_filter is None or d in destination_filter]

    for destination in destinations:
        if max_fetches is not None and fetches >= max_fetches:
            break

        region = "domestic_ne" if destination in NE_AIRPORTS else "international"

        for date in dates:
            if max_fetches is not None and fetches >= max_fetches:
                break

            fares = _fetch_flight(origin, destination, date)
            fetches += 1
            if not fares:
                continue

            for fare_data in fares:
                full = {**fare_data, "origin": origin, "destination": destination, "region": region}
                saved.append(full)

                if not dry_run:
                    route = _get_or_create_route(db, origin, destination, region)
                    fare = RawFare(
                        route_id=route.id,
                        price=fare_data["price"],
                        airline=fare_data["airline"],
                        layover_mins=fare_data["layover_mins"],
                        outbound_date=fare_data["outbound_date"],
                        book_url=fare_data.get("book_url", ""),
                        scraped_at=datetime.now(timezone.utc),
                    )
                    db.add(fare)

            if not dry_run:
                db.commit()

            logger.info(
                f"[scraper] {origin}→{destination} {date}: {len(fares)} fares"
                f"{' (dry-run)' if dry_run else ''}"
            )

    logger.info(f"[scraper] {origin}: {len(saved)} total fares ({fetches} API calls)")
    return saved, fetches


def run_all_airports(
    dry_run: bool = False,
    max_fetches: int | None = None,
    destination_airports: list[str] | None = None,
) -> list[dict]:
    """Scrape all origin airports.

    Args:
        destination_airports: If set (from country picker), only search these destinations.
    """
    all_fares: list[dict] = []
    db = SessionLocal()
    remaining = max_fetches
    try:
        for airport in AIRPORTS:
            if remaining is not None and remaining <= 0:
                break
            fares, used = scrape_airport(
                airport, db,
                dry_run=dry_run,
                max_fetches=remaining,
                destination_filter=destination_airports,
            )
            all_fares.extend(fares)
            if remaining is not None:
                remaining -= used
    finally:
        db.close()
    return all_fares


# ---------------------------------------------------------------------------
# CLI: python -m backend.scraper [--dry-run] [--airport HYD]
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import argparse, json
    logging.basicConfig(level=logging.INFO)

    parser = argparse.ArgumentParser(description="Flight deal scraper")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--airport", help="Single airport IATA code")
    parser.add_argument("--dest", help="Single destination (use with --airport)")
    parser.add_argument("--date", help="Single date YYYY-MM-DD (use with --airport)")
    args = parser.parse_args()

    init_db()

    if args.airport and args.dest and args.date:
        # Quick single-route test
        fares = _fetch_flight(args.airport.upper(), args.dest.upper(), args.date)
        print(json.dumps(fares, indent=2))
        print(f"Total: {len(fares)} fares")
    elif args.airport:
        db = SessionLocal()
        try:
            results, _ = scrape_airport(args.airport.upper(), db, dry_run=args.dry_run)
        finally:
            db.close()
        print(json.dumps(results[:3], indent=2, default=str))
        print(f"Total: {len(results)} fares")
    else:
        results = run_all_airports(dry_run=args.dry_run)
        print(f"Grand total: {len(results)} fares")

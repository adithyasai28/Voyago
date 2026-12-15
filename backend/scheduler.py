"""
scheduler.py — APScheduler cron job running daily at 6:00 AM IST.

Pipeline:
  1. scraper.run_all_airports()       — fetch new fares from SerpAPI
  2. scorer_rules.update_price_medians() — refresh 30-day medians
  3. scorer_rules.score_new_fares()   — apply rule scoring
  4. scorer_llm.score_new_fares()     — apply LLM scoring (codegemma:7b via Ollama)
"""

import logging

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from backend.config import CRON_HOUR, CRON_MINUTE
from backend.db import init_db

logger = logging.getLogger(__name__)


def run_pipeline(
    max_fetches: int | None = None,
    destination_airports: list[str] | None = None,
) -> None:
    """Full ingestion + scoring pipeline.

    Args:
        destination_airports: If set (from country picker), only scrape these destinations.
    """
    logger.info("[scheduler] ===== Pipeline start =====")

    # 1. Scrape
    from backend.scraper import run_all_airports
    fares = run_all_airports(max_fetches=max_fetches, destination_airports=destination_airports)
    logger.info(f"[scheduler] Scraped {len(fares)} fares")

    # 2. Update medians
    from backend.scorer_rules import update_price_medians
    update_price_medians()

    # 3. Rule scoring
    from backend.scorer_rules import score_new_fares as rules_score
    n_rules = rules_score()
    logger.info(f"[scheduler] Rule-scored {n_rules} fares")

    # 4. LLM scoring (limit to 50 per run to avoid timeouts)
    from backend.scorer_llm import score_new_fares as llm_score
    n_llm = llm_score(max_fares=50)
    logger.info(f"[scheduler] LLM-scored {n_llm} fares")

    logger.info("[scheduler] ===== Pipeline complete =====")


def start_scheduler() -> None:
    """Start the blocking APScheduler. Called by main.py in a background thread."""
    scheduler = BlockingScheduler(timezone="Asia/Kolkata")
    trigger = CronTrigger(hour=CRON_HOUR, minute=CRON_MINUTE, timezone="Asia/Kolkata")
    scheduler.add_job(run_pipeline, trigger, id="daily_ingest", replace_existing=True)
    logger.info(f"[scheduler] Scheduled daily at {CRON_HOUR:02d}:{CRON_MINUTE:02d} IST")
    scheduler.start()


# ---------------------------------------------------------------------------
# CLI: python -m backend.scheduler --run-once
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import argparse

    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-once", action="store_true", help="Run pipeline once and exit")
    args = parser.parse_args()

    init_db()

    if args.run_once:
        run_pipeline()
    else:
        start_scheduler()

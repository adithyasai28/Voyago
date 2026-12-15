"""
scorer_llm.py — Score flight deals using Ollama (codegemma:7b).

Uses Langfuse's OpenAI drop-in → pointed at Ollama's OpenAI-compatible endpoint.
This means every LLM call is automatically recorded in Langfuse with:
  - model, prompt, response, latency, token counts
No manual trace code needed.

Ollama OpenAI endpoint: http://localhost:11434/v1
Langfuse drop-in:       from langfuse.openai import openai
"""

import json
import logging
import re
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from backend.config import OLLAMA_HOST, OLLAMA_MODEL
from backend.db import DealLLM, PriceHistory, RawFare, SessionLocal, init_db

logger = logging.getLogger(__name__)

FALLBACK_MEDIAN = 8000.0   # ₹ used during first-30-days warmup


# ---------------------------------------------------------------------------
# Build the LLM client — langfuse.openai drop-in if keys configured,
# otherwise plain openai pointed at Ollama.
# ---------------------------------------------------------------------------
def _make_client():
    """
    Return an OpenAI-compatible client pointed at Ollama.
    Uses langfuse.openai drop-in for automatic tracing if keys are set.
    Falls back to plain openai if langfuse is not configured.
    """
    base_url = f"{OLLAMA_HOST}/v1"
    api_key  = "ollama"   # Ollama ignores the key but OpenAI client requires one

    try:
        from langfuse.openai import OpenAI
        client = OpenAI(base_url=base_url, api_key=api_key)
        logger.debug("[scorer_llm] Using langfuse.openai drop-in for tracing")
        return client
    except Exception:
        # Fallback to plain openai (no tracing)
        from openai import OpenAI
        return OpenAI(base_url=base_url, api_key=api_key)

_client = None

def get_client():
    global _client
    if _client is None:
        _client = _make_client()
    return _client


# ---------------------------------------------------------------------------
# Prompt
# ---------------------------------------------------------------------------
def _build_prompt(fare: RawFare, median_30d: float) -> str:
    pct_off = round((1 - fare.price / median_30d) * 100) if median_30d else 0
    return f"""You are a flight deal analyst. Evaluate this flight deal and return ONLY valid JSON.

Deal details:
  Route    : {fare.route.origin} → {fare.route.destination}
  Region   : {fare.route.region}
  Price    : ₹{fare.price:,.0f}
  Airline  : {fare.airline}
  Layover  : {fare.layover_mins} minutes {"(direct)" if fare.layover_mins == 0 else ""}
  Date     : {fare.outbound_date or "flexible"}
  30-day median price: ₹{median_30d:,.0f}  ({pct_off}% {"below" if pct_off >= 0 else "above"} median)

Rate this deal and respond with ONLY this JSON (no extra text):
{{"score": <integer 1-10>, "summary": "<one sentence why>", "verdict": "<great|good|average|skip>"}}"""


# ---------------------------------------------------------------------------
# LLM call — Langfuse OpenAI drop-in records this automatically
# ---------------------------------------------------------------------------
def _call_llm(prompt: str, fare: RawFare) -> str:
    """
    Call Ollama via the OpenAI-compatible API.
    If langfuse.openai is active, this is automatically traced in Langfuse.
    """
    response = get_client().chat.completions.create(
        model=OLLAMA_MODEL,
        messages=[{"role": "user", "content": prompt}],
        # Langfuse-specific extras (ignored by plain openai):
        name="score-flight-deal",
        metadata={
            "fare_id":     fare.id,
            "route":       f"{fare.route.origin}→{fare.route.destination}",
            "price":       fare.price,
            "airline":     fare.airline,
            "outbound":    fare.outbound_date,
        },
    )
    return response.choices[0].message.content


def _parse_response(raw: str) -> dict:
    """Extract JSON from the LLM response, even if it has extra text."""
    try:
        return json.loads(raw.strip())
    except json.JSONDecodeError:
        pass

    match = re.search(r'\{[^{}]+\}', raw, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass

    logger.warning(f"[scorer_llm] Could not parse LLM response: {raw[:200]}")
    return {"score": -1, "summary": "Parsing failed", "verdict": "skip"}


# ---------------------------------------------------------------------------
# Score a single fare
# ---------------------------------------------------------------------------
def score_fare(fare: RawFare, db: Session) -> DealLLM:
    ph = (
        db.query(PriceHistory)
        .filter_by(route_id=fare.route_id)
        .order_by(PriceHistory.updated_at.desc())
        .first()
    )
    median_30d = ph.median_30d if ph else FALLBACK_MEDIAN
    prompt     = _build_prompt(fare, median_30d)

    try:
        raw    = _call_llm(prompt, fare)
        result = _parse_response(raw)
    except Exception as e:
        logger.error(f"[scorer_llm] Ollama error for fare {fare.id}: {e}")
        result = {"score": -1, "summary": f"LLM error: {e}", "verdict": "skip"}

    deal = DealLLM(
        raw_fare_id=fare.id,
        score=int(result.get("score", -1)),
        summary=result.get("summary", ""),
        verdict=result.get("verdict", "skip"),
        scored_at=datetime.now(timezone.utc),
    )
    db.add(deal)
    db.commit()
    db.refresh(deal)
    logger.info(f"[scorer_llm] Fare {fare.id} → score={deal.score}, verdict={deal.verdict}")
    return deal


# ---------------------------------------------------------------------------
# Score all unscored fares
# ---------------------------------------------------------------------------
def score_new_fares(max_fares: int | None = None) -> int:
    """Score unscored RawFare items.

    Args:
        max_fares: Limit number of fares to score per run (None = all).
                   Recommended: 25-50 to avoid timeouts in pipeline.

    Returns:
        Count of fares successfully scored.
    """
    db = SessionLocal()
    scored = 0
    try:
        unscored = (
            db.query(RawFare)
            .outerjoin(DealLLM, RawFare.id == DealLLM.raw_fare_id)
            .filter(DealLLM.id == None)
            .all()
        )

        if max_fares:
            unscored = unscored[:max_fares]

        logger.info(f"[scorer_llm] {len(unscored)} unscored fares to process")
        for fare in unscored:
            try:
                score_fare(fare, db)
                scored += 1
            except KeyboardInterrupt:
                logger.warning(f"[scorer_llm] Interrupted at fare {fare.id}")
                break
            except Exception as e:
                logger.error(f"[scorer_llm] Error scoring fare {fare.id}: {e}")
                deal = DealLLM(
                    raw_fare_id=fare.id,
                    score=-1,
                    summary=f"Scoring failed: {str(e)[:100]}",
                    verdict="skip",
                    scored_at=datetime.now(timezone.utc),
                )
                db.add(deal)
                db.commit()
                scored += 1
    finally:
        db.close()
    return scored


# ---------------------------------------------------------------------------
# CLI: python -m backend.scorer_llm --test
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import argparse

    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser()
    parser.add_argument("--test", action="store_true", help="Score one fake deal to test Ollama")
    args = parser.parse_args()

    if args.test:
        print(f"Testing Ollama with model: {OLLAMA_MODEL}")
        test_prompt = """You are a flight deal analyst. Evaluate this flight deal and return ONLY valid JSON.

Deal details:
  Route    : HYD → BKK
  Region   : international
  Price    : ₹12,500
  Airline  : IndiGo
  Layover  : 120 minutes
  Date     : 2026-08-15
  30-day median price: ₹22,000  (43% below median)

Rate this deal and respond with ONLY this JSON (no extra text):
{"score": <integer 1-10>, "summary": "<one sentence why>", "verdict": "<great|good|average|skip>"}"""

        try:
            from openai import OpenAI
            client = OpenAI(base_url=f"{OLLAMA_HOST}/v1", api_key="ollama")
            resp = client.chat.completions.create(
                model=OLLAMA_MODEL,
                messages=[{"role": "user", "content": test_prompt}],
            )
            raw = resp.choices[0].message.content
            print(f"\nRaw response:\n{raw}")
            parsed = _parse_response(raw)
            print(f"\nParsed: {json.dumps(parsed, indent=2)}")
        except Exception as e:
            print(f"Error: {e}")
    else:
        init_db()
        n = score_new_fares()
        print(f"Scored {n} fares.")

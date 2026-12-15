"""
tracing.py — Langfuse setup via env vars.

Langfuse's OpenAI drop-in (from langfuse.openai import openai) reads
LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY / LANGFUSE_HOST automatically.
We just need to push the .env values into os.environ before first import.
"""

import logging
import os

logger = logging.getLogger(__name__)

_active = False


def init_langfuse() -> bool:
    """
    Set Langfuse env vars from .env so the langfuse.openai drop-in picks them up.
    Returns True if keys are configured, False if tracing is disabled.
    """
    global _active
    try:
        from backend.config import LANGFUSE_HOST, LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY

        if not LANGFUSE_PUBLIC_KEY or not LANGFUSE_SECRET_KEY:
            logger.info(
                "[langfuse] Keys not set — tracing disabled. "
                "Add LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY to .env"
            )
            return False

        os.environ["LANGFUSE_PUBLIC_KEY"] = LANGFUSE_PUBLIC_KEY
        os.environ["LANGFUSE_SECRET_KEY"] = LANGFUSE_SECRET_KEY
        os.environ["LANGFUSE_HOST"]       = LANGFUSE_HOST

        _active = True
        logger.info(f"[langfuse] ✅ Tracing active → {LANGFUSE_HOST}")
        return True

    except Exception as e:
        logger.error(f"[langfuse] Init failed: {e}")
        return False


def is_active() -> bool:
    return _active

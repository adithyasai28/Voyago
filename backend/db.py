"""
SQLAlchemy models.
- SQLite locally (DATABASE_URL=sqlite:///./deals.db)
- Postgres on Render (DATABASE_URL injected automatically)
"""

from datetime import datetime, timezone

from sqlalchemy import (
    Column, DateTime, Float, ForeignKey, Integer, JSON, String, Text, create_engine
)
from sqlalchemy.orm import DeclarativeBase, relationship, sessionmaker

from backend.config import DATABASE_URL

# ---------------------------------------------------------------------------
# Engine & session factory
# ---------------------------------------------------------------------------
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    """FastAPI dependency that yields a DB session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Base
# ---------------------------------------------------------------------------
class Base(DeclarativeBase):
    pass


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
class Route(Base):
    __tablename__ = "routes"

    id          = Column(Integer, primary_key=True, index=True)
    origin      = Column(String(10), nullable=False)
    destination = Column(String(10), nullable=False)
    region      = Column(String(20), nullable=False)  # "international" | "domestic_ne"

    fares = relationship("RawFare", back_populates="route")
    price_histories = relationship("PriceHistory", back_populates="route")


class RawFare(Base):
    __tablename__ = "raw_fares"

    id           = Column(Integer, primary_key=True, index=True)
    route_id     = Column(Integer, ForeignKey("routes.id"), nullable=False)
    price        = Column(Float, nullable=False)          # ₹
    airline      = Column(String(100))
    layover_mins = Column(Integer, default=0)             # 0 = direct
    outbound_date = Column(String(10))                    # YYYY-MM-DD
    book_url     = Column(String(500), nullable=True)     # Google Flights booking link
    scraped_at   = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    route      = relationship("Route", back_populates="fares")
    deal_llm   = relationship("DealLLM",   back_populates="fare", uselist=False)
    deal_rules = relationship("DealRules",  back_populates="fare", uselist=False)


class PriceHistory(Base):
    __tablename__ = "price_history"

    id         = Column(Integer, primary_key=True, index=True)
    route_id   = Column(Integer, ForeignKey("routes.id"), nullable=False)
    median_30d = Column(Float, nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    route = relationship("Route", back_populates="price_histories")


class DealLLM(Base):
    __tablename__ = "deals_llm"

    id          = Column(Integer, primary_key=True, index=True)
    raw_fare_id = Column(Integer, ForeignKey("raw_fares.id"), nullable=False, unique=True)
    score       = Column(Integer, default=-1)    # 1–10, -1 = scoring failed
    summary     = Column(Text)
    verdict     = Column(String(20))             # great | good | average | skip
    scored_at   = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    fare = relationship("RawFare", back_populates="deal_llm")


class DealRules(Base):
    __tablename__ = "deals_rules"

    id          = Column(Integer, primary_key=True, index=True)
    raw_fare_id = Column(Integer, ForeignKey("raw_fares.id"), nullable=False, unique=True)
    score       = Column(Integer, default=0)     # 0 | 1
    flags       = Column(JSON, default=list)     # ["price_below_median", "short_layover", ...]
    scored_at   = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    fare = relationship("RawFare", back_populates="deal_rules")


# ---------------------------------------------------------------------------
# Init helper
# ---------------------------------------------------------------------------
def init_db():
    """Create all tables if they don't exist, and apply any pending migrations."""
    Base.metadata.create_all(bind=engine)

    # Migration: rename booking_url → book_url (added in v2)
    try:
        with engine.connect() as conn:
            from sqlalchemy import text
            result = conn.execute(text("PRAGMA table_info(raw_fares)"))
            cols = [row[1] for row in result]
            if "booking_url" in cols and "book_url" not in cols:
                conn.execute(text("ALTER TABLE raw_fares RENAME COLUMN booking_url TO book_url"))
                conn.commit()
    except Exception:
        pass  # Non-SQLite (Postgres) or column already migrated


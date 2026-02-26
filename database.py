"""
database.py — SQLAlchemy ORM models and database helpers for the SERP Heatmap Tool.
Handles keywords, locations, and SERP result storage in SQLite.
"""

from datetime import datetime
from sqlalchemy import create_engine, Column, Integer, String, DateTime, ForeignKey
from sqlalchemy.orm import DeclarativeBase, sessionmaker, relationship
import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./data/serp.db")

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


class Keyword(Base):
    __tablename__ = "keywords"

    id = Column(Integer, primary_key=True, index=True)
    keyword = Column(String, unique=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    results = relationship("SerpResult", back_populates="keyword_rel", cascade="all, delete")


class Location(Base):
    __tablename__ = "locations"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)           # human label, e.g. "Downtown Chicago"
    value = Column(String, nullable=False)          # zip code, neighborhood, or GPS coords
    created_at = Column(DateTime, default=datetime.utcnow)
    results = relationship("SerpResult", back_populates="location_rel", cascade="all, delete")


class SerpResult(Base):
    __tablename__ = "serp_results"

    id = Column(Integer, primary_key=True, index=True)
    keyword_id = Column(Integer, ForeignKey("keywords.id"), nullable=False)
    location_id = Column(Integer, ForeignKey("locations.id"), nullable=False)
    organic_rank = Column(Integer, nullable=True)       # position in organic results (1-based)
    local_pack_rank = Column(Integer, nullable=True)    # position in local pack (1-based)
    map_pack_rank = Column(Integer, nullable=True)      # position in map pack (1-based)
    url = Column(String, nullable=True)                 # top organic URL found
    checked_at = Column(DateTime, default=datetime.utcnow)

    keyword_rel = relationship("Keyword", back_populates="results")
    location_rel = relationship("Location", back_populates="results")


def init_db():
    """Create all tables if they don't exist."""
    os.makedirs("data", exist_ok=True)
    Base.metadata.create_all(bind=engine)


def get_db():
    """FastAPI dependency: yield a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

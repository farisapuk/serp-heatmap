"""
main.py — FastAPI backend for the Local SERP Heatmap Tool.

Run with: uvicorn main:app --host 0.0.0.0 --port 8000 --reload

Endpoints:
  GET  /                          -> serve frontend dashboard
  GET  /api/keywords              -> list all keywords
  POST /api/keywords              -> add a keyword
  DELETE /api/keywords/{id}       -> remove a keyword
  GET  /api/locations             -> list all locations
  POST /api/locations             -> add a location
  DELETE /api/locations/{id}      -> remove a location
  POST /api/run-scan              -> trigger a SERP scan (runs in background)
  GET  /api/results               -> get all scan results (latest 500)
  GET  /api/results/{keyword}     -> get results for one keyword
  GET  /heatmap/{keyword}         -> serve the heatmap PNG for a keyword
"""

import os
from pathlib import Path
from datetime import datetime
from fastapi import FastAPI, Depends, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import get_db, init_db, Keyword, Location, SerpResult, SessionLocal
from serp_client import query_serp
from heatmap import generate_heatmap

# ── App setup ──────────────────────────────────────────────────────────────────
app = FastAPI(title="SERP Heatmap Tool", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

HEATMAP_DIR = os.getenv("HEATMAP_DIR", "./data/heatmaps")
FRONTEND_DIR = Path(__file__).parent / "frontend"


@app.on_event("startup")
def startup():
    init_db()
    os.makedirs(HEATMAP_DIR, exist_ok=True)


# ── Pydantic schemas ───────────────────────────────────────────────────────────
class KeywordIn(BaseModel):
    keyword: str


class LocationIn(BaseModel):
    name: str    # human label  e.g. "Downtown Chicago"
    value: str   # zip/coords   e.g. "60601" or "41.8827,-87.6233"


# ── Frontend ───────────────────────────────────────────────────────────────────
@app.get("/", response_class=HTMLResponse)
def serve_frontend():
    index = FRONTEND_DIR / "index.html"
    return HTMLResponse(content=index.read_text())


# ── Keywords ───────────────────────────────────────────────────────────────────
@app.get("/api/keywords")
def list_keywords(db: Session = Depends(get_db)):
    return db.query(Keyword).all()


@app.post("/api/keywords", status_code=201)
def add_keyword(body: KeywordIn, db: Session = Depends(get_db)):
    existing = db.query(Keyword).filter(Keyword.keyword == body.keyword).first()
    if existing:
        raise HTTPException(400, "Keyword already exists")
    kw = Keyword(keyword=body.keyword)
    db.add(kw)
    db.commit()
    db.refresh(kw)
    return kw


@app.delete("/api/keywords/{keyword_id}")
def delete_keyword(keyword_id: int, db: Session = Depends(get_db)):
    kw = db.query(Keyword).filter(Keyword.id == keyword_id).first()
    if not kw:
        raise HTTPException(404, "Keyword not found")
    db.delete(kw)
    db.commit()
    return {"ok": True}


# ── Locations ──────────────────────────────────────────────────────────────────
@app.get("/api/locations")
def list_locations(db: Session = Depends(get_db)):
    return db.query(Location).all()


@app.post("/api/locations", status_code=201)
def add_location(body: LocationIn, db: Session = Depends(get_db)):
    loc = Location(name=body.name, value=body.value)
    db.add(loc)
    db.commit()
    db.refresh(loc)
    return loc


@app.delete("/api/locations/{location_id}")
def delete_location(location_id: int, db: Session = Depends(get_db)):
    loc = db.query(Location).filter(Location.id == location_id).first()
    if not loc:
        raise HTTPException(404, "Location not found")
    db.delete(loc)
    db.commit()
    return {"ok": True}


# ── SERP Scan ──────────────────────────────────────────────────────────────────
def _run_scan(db_session_factory):
    """Background task: scan every keyword x location combination."""
    db = db_session_factory()
    try:
        keywords = db.query(Keyword).all()
        locations = db.query(Location).all()

        for kw in keywords:
            for loc in locations:
                try:
                    data = query_serp(kw.keyword, loc.value)
                    result = SerpResult(
                        keyword_id=kw.id,
                        location_id=loc.id,
                        organic_rank=data["organic_rank"],
                        local_pack_rank=data["local_pack_rank"],
                        map_pack_rank=data["map_pack_rank"],
                        url=data["url"],
                        checked_at=datetime.utcnow(),
                    )
                    db.add(result)
                    db.commit()
                except Exception as e:
                    print(f"[scan] Error for '{kw.keyword}' @ '{loc.name}': {e}")

        # Regenerate heatmaps for all keywords after scan
        for kw in keywords:
            _generate_keyword_heatmap(kw.keyword, db)

    finally:
        db.close()


def _generate_keyword_heatmap(keyword: str, db):
    """Generate PNG heatmap for a single keyword using latest scan data."""
    kw_row = db.query(Keyword).filter(Keyword.keyword == keyword).first()
    if not kw_row:
        return
    locations = db.query(Location).all()
    location_labels = []
    ranks = []
    for loc in locations:
        latest = (
            db.query(SerpResult)
            .filter(SerpResult.keyword_id == kw_row.id, SerpResult.location_id == loc.id)
            .order_by(SerpResult.checked_at.desc())
            .first()
        )
        location_labels.append(loc.name)
        ranks.append(latest.organic_rank if latest else None)
    if location_labels:
        generate_heatmap(keyword, location_labels, ranks)


@app.post("/api/run-scan")
def run_scan(background_tasks: BackgroundTasks):
    """Trigger a full SERP scan for all keywords x locations (runs in background)."""
    background_tasks.add_task(_run_scan, SessionLocal)
    return {"message": "Scan started in background — check /api/results for updates"}


# ── Results ────────────────────────────────────────────────────────────────────
@app.get("/api/results")
def get_all_results(db: Session = Depends(get_db)):
    results = db.query(SerpResult).order_by(SerpResult.checked_at.desc()).limit(500).all()
    return [
        {
            "id": r.id,
            "keyword": r.keyword_rel.keyword,
            "location": r.location_rel.name,
            "organic_rank": r.organic_rank,
            "local_pack_rank": r.local_pack_rank,
            "map_pack_rank": r.map_pack_rank,
            "url": r.url,
            "checked_at": r.checked_at.isoformat(),
        }
        for r in results
    ]


@app.get("/api/results/{keyword}")
def get_results_by_keyword(keyword: str, db: Session = Depends(get_db)):
    kw_row = db.query(Keyword).filter(Keyword.keyword == keyword).first()
    if not kw_row:
        raise HTTPException(404, "Keyword not found")
    results = (
        db.query(SerpResult)
        .filter(SerpResult.keyword_id == kw_row.id)
        .order_by(SerpResult.checked_at.desc())
        .all()
    )
    return [
        {
            "location": r.location_rel.name,
            "organic_rank": r.organic_rank,
            "local_pack_rank": r.local_pack_rank,
            "map_pack_rank": r.map_pack_rank,
            "url": r.url,
            "checked_at": r.checked_at.isoformat(),
        }
        for r in results
    ]


# ── Heatmap image endpoint ─────────────────────────────────────────────────────
@app.get("/heatmap/{keyword}")
def serve_heatmap(keyword: str, db: Session = Depends(get_db)):
    """Regenerate and serve the heatmap PNG for a given keyword."""
    _generate_keyword_heatmap(keyword, db)
    safe_name = keyword.replace(" ", "_").replace("/", "-")
    path = os.path.join(HEATMAP_DIR, f"{safe_name}.png")
    if not os.path.exists(path):
        raise HTTPException(404, "Heatmap not found — run a scan first")
    return FileResponse(path, media_type="image/png")

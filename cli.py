#!/usr/bin/env python3
"""
cli.py — Command-line runner for automated daily SERP scans.

Usage:
    python cli.py --run-all          # scan all keywords x locations
    python cli.py --keyword "term"   # scan one keyword across all locations
    python cli.py --list             # show all keywords and locations

Schedule with cron (run daily at 6am):
    0 6 * * * cd /opt/serp-heatmap && /opt/serp-heatmap/venv/bin/python cli.py --run-all >> /var/log/serp-heatmap.log 2>&1
"""

import argparse
import sys
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

from database import init_db, SessionLocal, Keyword, Location, SerpResult
from serp_client import query_serp
from heatmap import generate_heatmap


def run_scan_for_keyword(keyword_row, locations, db):
    """Run SERP scan for one keyword across all locations and save results."""
    print(f"  Scanning '{keyword_row.keyword}' across {len(locations)} locations...")
    for loc in locations:
        try:
            data = query_serp(keyword_row.keyword, loc.value)
            result = SerpResult(
                keyword_id=keyword_row.id,
                location_id=loc.id,
                organic_rank=data["organic_rank"],
                local_pack_rank=data["local_pack_rank"],
                map_pack_rank=data["map_pack_rank"],
                url=data["url"],
                checked_at=datetime.utcnow(),
            )
            db.add(result)
            db.commit()
            rank_str = str(data["organic_rank"]) if data["organic_rank"] else "-"
            print(f"    [{loc.name}] organic={rank_str}  local={data['local_pack_rank']}  map={data['map_pack_rank']}")
        except Exception as e:
            print(f"    ERROR [{loc.name}]: {e}")

    # Regenerate heatmap after scanning all locations for this keyword
    location_labels = [l.name for l in locations]
    ranks = []
    for loc in locations:
        latest = (
            db.query(SerpResult)
            .filter(SerpResult.keyword_id == keyword_row.id, SerpResult.location_id == loc.id)
            .order_by(SerpResult.checked_at.desc())
            .first()
        )
        ranks.append(latest.organic_rank if latest else None)
    path = generate_heatmap(keyword_row.keyword, location_labels, ranks)
    print(f"    Heatmap saved -> {path}")


def cmd_run_all():
    """Scan all keywords x all locations."""
    init_db()
    db = SessionLocal()
    keywords = db.query(Keyword).all()
    locations = db.query(Location).all()

    if not keywords:
        print("No keywords found. Add some via the web dashboard or API.")
        db.close()
        sys.exit(1)
    if not locations:
        print("No locations found. Add some via the web dashboard or API.")
        db.close()
        sys.exit(1)

    print(f"\n[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Starting full SERP scan")
    print(f"  Keywords: {len(keywords)}  |  Locations: {len(locations)}\n")

    for kw in keywords:
        run_scan_for_keyword(kw, locations, db)

    db.close()
    print("\nScan complete.")


def cmd_scan_keyword(keyword_str: str):
    """Scan a single keyword across all locations."""
    init_db()
    db = SessionLocal()
    kw_row = db.query(Keyword).filter(Keyword.keyword == keyword_str).first()
    if not kw_row:
        print(f"Keyword '{keyword_str}' not found in database.")
        db.close()
        sys.exit(1)
    locations = db.query(Location).all()
    run_scan_for_keyword(kw_row, locations, db)
    db.close()


def cmd_list():
    """List all keywords and locations in the database."""
    init_db()
    db = SessionLocal()
    print("\nKeywords:")
    for kw in db.query(Keyword).all():
        print(f"  [{kw.id}] {kw.keyword}")
    print("\nLocations:")
    for loc in db.query(Location).all():
        print(f"  [{loc.id}] {loc.name} ({loc.value})")
    db.close()


def main():
    parser = argparse.ArgumentParser(description="SERP Heatmap CLI runner")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--run-all", action="store_true", help="Scan all keywords x locations")
    group.add_argument("--keyword", type=str, help="Scan one keyword across all locations")
    group.add_argument("--list", action="store_true", help="List all keywords and locations")
    args = parser.parse_args()

    if args.run_all:
        cmd_run_all()
    elif args.keyword:
        cmd_scan_keyword(args.keyword)
    elif args.list:
        cmd_list()


if __name__ == "__main__":
    main()

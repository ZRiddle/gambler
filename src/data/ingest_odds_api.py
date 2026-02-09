#!/usr/bin/env python3
"""Ingest historical odds from The Odds API into the unified schema.

Fetches historical odds snapshots and scores, normalizes to the
historical_odds and game_result tables.

Usage:
    poetry run python -m src.data.ingest_odds_api --sport basketball_nba --start 2025-01-01 --end 2026-01-31
    poetry run python -m src.data.ingest_odds_api --scores-only --sport basketball_nba --days 10
"""

import argparse
import os
import sqlite3
import time
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

import requests

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "bet.db")
ODDS_API_KEY = os.environ.get("ODDS_API_KEY", "")
ODDS_API_BASE = "https://api.the-odds-api.com/v4"

# Known sharp books
SHARP_BOOKS = {"pinnacle", "betfair_ex_uk", "betfair_ex_eu"}

# Map Odds API book keys to our book_id
BOOK_ID_MAP = {
    "bovada": 1,
    "betus": 2,
    "betonlineag": 3,
    "everygame": 4,
    "mybookieag": None,
    "betmgm": None,
    "draftkings": None,
    "fanduel": None,
    "pinnacle": None,  # Sharp reference, not a soft book we bet at
}

# Credits per call: historical odds = 10 per region per market
# h2h+spreads+totals for 1 region = 30 credits
CREDITS_PER_HISTORICAL = 30
CREDITS_PER_SCORES = 1


def get_month_key() -> str:
    """Get current month key for quota tracking."""
    return datetime.now(timezone.utc).strftime("%Y-%m")


def check_quota(conn: sqlite3.Connection, credits_needed: int) -> bool:
    """Check if we have enough API credits remaining."""
    month = get_month_key()
    row = conn.execute(
        "SELECT credits_used, credits_limit FROM api_quota_usage WHERE month = ?",
        (month,)
    ).fetchone()

    if not row:
        # Initialize quota for this month
        conn.execute(
            "INSERT INTO api_quota_usage (month, credits_limit) VALUES (?, 500)",
            (month,)
        )
        conn.commit()
        return credits_needed <= 500

    used, limit = row
    return (used + credits_needed) <= limit


def record_usage(conn: sqlite3.Connection, credits: int, category: str = "historical"):
    """Record API credit usage."""
    month = get_month_key()
    col = f"{category}_credits"
    conn.execute(f"""
        INSERT INTO api_quota_usage (month, credits_used, {col})
        VALUES (?, ?, ?)
        ON CONFLICT(month) DO UPDATE SET
            credits_used = credits_used + ?,
            {col} = {col} + ?,
            updated_at = CURRENT_TIMESTAMP
    """, (month, credits, credits, credits, credits))
    conn.commit()


def already_ingested(conn: sqlite3.Connection, source: str, sport_key: str,
                     query_date: str, markets: str) -> bool:
    """Check if this data has already been ingested."""
    row = conn.execute(
        "SELECT id FROM ingestion_log WHERE source = ? AND sport_key = ? "
        "AND query_date = ? AND markets = ? AND status = 'success'",
        (source, sport_key, query_date, markets)
    ).fetchone()
    return row is not None


def fetch_historical_odds(sport_key: str, date: str,
                          markets: str = "h2h,spreads,totals") -> Optional[Dict]:
    """Fetch a historical odds snapshot from The Odds API."""
    if not ODDS_API_KEY:
        print("Error: ODDS_API_KEY not set")
        return None

    url = f"{ODDS_API_BASE}/historical/sports/{sport_key}/odds"
    params = {
        "apiKey": ODDS_API_KEY,
        "date": date,
        "markets": markets,
        "oddsFormat": "american",
        "regions": "us",
    }

    try:
        resp = requests.get(url, params=params, timeout=30)
        remaining = resp.headers.get("x-requests-remaining", "?")
        used = resp.headers.get("x-requests-used", "?")

        if resp.status_code == 200:
            print(f"    OK (remaining: {remaining}, used: {used})")
            return resp.json()
        elif resp.status_code == 422:
            print(f"    No data for {date}")
            return None
        elif resp.status_code == 429:
            print(f"    Rate limited! Remaining: {remaining}")
            return None
        else:
            print(f"    Error {resp.status_code}: {resp.text[:200]}")
            return None
    except Exception as e:
        print(f"    Exception: {e}")
        return None


def fetch_scores(sport_key: str, days_from: int = 3) -> List[Dict]:
    """Fetch completed game scores."""
    if not ODDS_API_KEY:
        return []

    url = f"{ODDS_API_BASE}/sports/{sport_key}/scores"
    params = {"apiKey": ODDS_API_KEY, "daysFrom": days_from}

    try:
        resp = requests.get(url, params=params, timeout=15)
        if resp.status_code == 200:
            return resp.json()
        return []
    except Exception:
        return []


def decimal_to_american(decimal_odds: float) -> int:
    """Convert decimal odds to American."""
    if decimal_odds >= 2.0:
        return int(round((decimal_odds - 1) * 100))
    elif decimal_odds > 1.0:
        return int(round(-100 / (decimal_odds - 1)))
    return 0


def ingest_historical_snapshot(conn: sqlite3.Connection, sport_key: str,
                                data: Dict, snapshot_date: str,
                                dry_run: bool = False) -> Dict:
    """Ingest a single historical odds snapshot into the database."""
    stats = {"events": 0, "odds_rows": 0}

    if not data or "data" not in data:
        return stats

    timestamp_str = data.get("timestamp", snapshot_date)
    # Parse snapshot timestamp
    try:
        snap_dt = datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
        snapshot_ts = int(snap_dt.timestamp())
    except (ValueError, TypeError):
        snapshot_ts = int(datetime.now(timezone.utc).timestamp())

    for event in data.get("data", []):
        event_id = event.get("id", "")
        home_team = event.get("home_team", "")
        away_team = event.get("away_team", "")
        commence_str = event.get("commence_time", "")

        if not home_team or not away_team:
            continue

        try:
            commence_dt = datetime.fromisoformat(commence_str.replace("Z", "+00:00"))
            commence_ts = int(commence_dt.timestamp())
        except (ValueError, TypeError):
            continue

        stats["events"] += 1

        for bookmaker in event.get("bookmakers", []):
            book_key = bookmaker.get("key", "")
            is_pinnacle = 1 if book_key in SHARP_BOOKS else 0
            book_id = BOOK_ID_MAP.get(book_key)

            for market in bookmaker.get("markets", []):
                market_key = market.get("key", "")

                for outcome in market.get("outcomes", []):
                    name = outcome.get("name", "")
                    price = outcome.get("price", 0)
                    point = outcome.get("point")

                    if not name or not price:
                        continue

                    # Convert to decimal if needed
                    if isinstance(price, int):
                        american = price
                        decimal_odds = (price / 100.0 + 1) if price > 0 else (100.0 / abs(price) + 1)
                    else:
                        american = price
                        decimal_odds = None

                    if not dry_run:
                        conn.execute("""
                            INSERT INTO historical_odds (
                                source, source_id, snapshot_timestamp,
                                sport_key, league,
                                home_team, away_team, commence_time,
                                market, outcome, point, period,
                                bookmaker, book_id,
                                price_american, price_decimal,
                                is_pinnacle
                            ) VALUES (?, ?, ?, ?, NULL, ?, ?, ?, ?, ?, ?, 'full_game',
                                      ?, ?, ?, ?, ?)
                        """, (
                            "odds_api", event_id, snapshot_ts,
                            sport_key,
                            home_team, away_team, commence_ts,
                            market_key, name, point,
                            book_key, book_id,
                            american, decimal_odds,
                            is_pinnacle,
                        ))
                    stats["odds_rows"] += 1

    return stats


def ingest_scores(conn: sqlite3.Connection, sport_key: str,
                  scores_data: List[Dict], dry_run: bool = False) -> Dict:
    """Ingest game scores into the game_result table."""
    stats = {"inserted": 0, "skipped": 0}

    for game in scores_data:
        if not game.get("completed"):
            continue

        event_id = game.get("id", "")
        home_team = game.get("home_team", "")
        away_team = game.get("away_team", "")
        commence_str = game.get("commence_time", "")

        try:
            commence_dt = datetime.fromisoformat(commence_str.replace("Z", "+00:00"))
            commence_ts = int(commence_dt.timestamp())
        except (ValueError, TypeError):
            continue

        # Extract scores
        game_scores = game.get("scores", [])
        home_score = None
        away_score = None
        for s in game_scores:
            if s.get("name") == home_team:
                home_score = int(s.get("score", 0))
            elif s.get("name") == away_team:
                away_score = int(s.get("score", 0))

        if home_score is None or away_score is None:
            continue

        if not dry_run:
            try:
                conn.execute("""
                    INSERT OR IGNORE INTO game_result (
                        source, source_event_id, sport_key,
                        home_team, away_team, commence_time,
                        home_score, away_score,
                        status, completed
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'completed', 1)
                """, (
                    "odds_api_scores", event_id, sport_key,
                    home_team, away_team, commence_ts,
                    home_score, away_score,
                ))
                stats["inserted"] += 1
            except sqlite3.IntegrityError:
                stats["skipped"] += 1
        else:
            stats["inserted"] += 1

    return stats


def run_historical_ingestion(sport_key: str, start_date: str, end_date: str,
                              snapshots_per_day: int = 3, dry_run: bool = False):
    """Run historical odds ingestion for a sport over a date range."""
    conn = sqlite3.connect(os.path.normpath(DB_PATH))

    # Initialize schema
    schema_path = os.path.join(os.path.dirname(__file__), "..", "db", "historical_schema.sql")
    if os.path.exists(schema_path):
        with open(schema_path) as f:
            conn.executescript(f.read())

    start = datetime.fromisoformat(start_date)
    end = datetime.fromisoformat(end_date)

    # Sample times for snapshots
    sample_hours = [12, 18, 23][:snapshots_per_day]
    markets = "h2h,spreads,totals"

    print(f"Historical ingestion: {sport_key}")
    print(f"  Range: {start_date} to {end_date}")
    print(f"  Snapshots/day: {snapshots_per_day}")
    print(f"  Markets: {markets}")

    total_stats = {"api_calls": 0, "events": 0, "odds_rows": 0, "skipped": 0}
    current = start

    while current <= end:
        date_str = current.strftime("%Y-%m-%d")

        for hour in sample_hours:
            full_date = f"{date_str}T{hour:02d}:00:00Z"

            # Check if already ingested
            if already_ingested(conn, "odds_api_historical", sport_key, full_date, markets):
                total_stats["skipped"] += 1
                current += timedelta(days=1)
                continue

            # Check quota
            if not check_quota(conn, CREDITS_PER_HISTORICAL):
                print(f"\n  Quota exhausted at {full_date}")
                conn.close()
                return

            print(f"  {full_date}...", end=" ", flush=True)
            data = fetch_historical_odds(sport_key, full_date, markets)
            total_stats["api_calls"] += 1

            # Record usage
            record_usage(conn, CREDITS_PER_HISTORICAL, "historical")

            if data and "data" in data:
                stats = ingest_historical_snapshot(conn, sport_key, data, full_date, dry_run)
                total_stats["events"] += stats["events"]
                total_stats["odds_rows"] += stats["odds_rows"]

                # Log ingestion
                if not dry_run:
                    conn.execute("""
                        INSERT OR REPLACE INTO ingestion_log (
                            source, sport_key, query_date, markets,
                            status, records_ingested, events_found
                        ) VALUES (?, ?, ?, ?, 'success', ?, ?)
                    """, (
                        "odds_api_historical", sport_key, full_date, markets,
                        stats["odds_rows"], stats["events"],
                    ))
                    conn.commit()

                print(f"{stats['events']} events, {stats['odds_rows']} odds")
            else:
                if not dry_run:
                    conn.execute("""
                        INSERT OR REPLACE INTO ingestion_log (
                            source, sport_key, query_date, markets,
                            status, records_ingested, events_found
                        ) VALUES (?, ?, ?, ?, 'no_data', 0, 0)
                    """, ("odds_api_historical", sport_key, full_date, markets))
                    conn.commit()

            time.sleep(0.5)  # Rate limit courtesy

        current += timedelta(days=1)

    conn.close()

    print(f"\n{'='*50}")
    print(f"Summary: {total_stats['api_calls']} API calls, "
          f"{total_stats['events']} events, {total_stats['odds_rows']} odds rows, "
          f"{total_stats['skipped']} skipped (already ingested)")


def run_scores_ingestion(sport_key: str, days: int = 10, dry_run: bool = False):
    """Fetch and store game scores for a sport."""
    conn = sqlite3.connect(os.path.normpath(DB_PATH))

    schema_path = os.path.join(os.path.dirname(__file__), "..", "db", "historical_schema.sql")
    if os.path.exists(schema_path):
        with open(schema_path) as f:
            conn.executescript(f.read())

    print(f"Fetching scores for {sport_key} (last {days} days)...")
    scores = fetch_scores(sport_key, days)

    if not scores:
        print("  No scores returned")
        conn.close()
        return

    record_usage(conn, CREDITS_PER_SCORES, "scores")

    completed = [s for s in scores if s.get("completed")]
    print(f"  {len(completed)} completed games out of {len(scores)} total")

    stats = ingest_scores(conn, sport_key, scores, dry_run)
    if not dry_run:
        conn.commit()
    conn.close()

    print(f"  Inserted: {stats['inserted']}, Skipped (existing): {stats['skipped']}")


def main():
    parser = argparse.ArgumentParser(description="Ingest historical odds from The Odds API")
    parser.add_argument("--sport", required=True, help="Odds API sport key")
    parser.add_argument("--start", help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end", help="End date (YYYY-MM-DD)")
    parser.add_argument("--snapshots-per-day", type=int, default=3)
    parser.add_argument("--scores-only", action="store_true",
                        help="Only fetch scores, no historical odds")
    parser.add_argument("--days", type=int, default=10,
                        help="Days back for scores")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if not ODDS_API_KEY:
        print("Error: ODDS_API_KEY not set")
        return

    if args.scores_only:
        run_scores_ingestion(args.sport, args.days, args.dry_run)
    else:
        if not args.start or not args.end:
            print("Error: --start and --end required for historical ingestion")
            return
        run_historical_ingestion(args.sport, args.start, args.end,
                                  args.snapshots_per_day, args.dry_run)


if __name__ == "__main__":
    main()

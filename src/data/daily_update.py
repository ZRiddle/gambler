#!/usr/bin/env python3
"""Daily incremental update job.

Runs three jobs:
1. Grade newly completed shadow bets
2. Capture closing lines for recently placed bets
3. Ingest latest scores into game_result table

Usage:
    poetry run python -m src.data.daily_update [--dry-run]
"""

import argparse
import os
import sqlite3
from datetime import datetime, timezone

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "bet.db")
ODDS_API_KEY = os.environ.get("ODDS_API_KEY", "")

# Sports to grade scores for
SCORE_SPORTS = [
    "basketball_nba",
    "basketball_ncaab",
    "icehockey_nhl",
    "americanfootball_nfl",
    "americanfootball_ncaaf",
    "baseball_mlb",
    "mma_mixed_martial_arts",
    "soccer_epl",
    "soccer_germany_bundesliga",
    "soccer_spain_la_liga",
    "soccer_italy_serie_a",
    "soccer_france_ligue_one",
    "soccer_usa_mls",
]


def run_daily(dry_run: bool = False):
    """Run all daily update jobs."""
    print(f"Daily Update - {datetime.now(timezone.utc).isoformat()}")
    print("=" * 50)

    if not ODDS_API_KEY:
        print("Warning: ODDS_API_KEY not set. Skipping API-dependent jobs.")

    # Job 1: Grade shadow bets
    print("\n[1/3] Grading shadow bets...")
    try:
        from src.data.grade_shadow_bets import run_grading
        run_grading(days_back=5, dry_run=dry_run)
    except Exception as e:
        print(f"  Error: {e}")

    # Job 2: Ingest scores
    if ODDS_API_KEY:
        print("\n[2/3] Ingesting scores...")
        try:
            from src.data.ingest_odds_api import run_scores_ingestion
            for sport_key in SCORE_SPORTS:
                try:
                    run_scores_ingestion(sport_key, days=5, dry_run=dry_run)
                except Exception as e:
                    print(f"  Error for {sport_key}: {e}")
        except Exception as e:
            print(f"  Error: {e}")
    else:
        print("\n[2/3] Skipping score ingestion (no API key)")

    # Job 3: Summary stats
    print("\n[3/3] Summary stats...")
    try:
        conn = sqlite3.connect(os.path.normpath(DB_PATH))

        # Shadow bet stats
        row = conn.execute("""
            SELECT
                COUNT(*) as total,
                SUM(CASE WHEN is_graded = 1 THEN 1 ELSE 0 END) as graded,
                SUM(CASE WHEN is_winner = 1 THEN 1 ELSE 0 END) as wins,
                SUM(CASE WHEN is_winner = 0 AND is_graded = 1 THEN 1 ELSE 0 END) as losses
            FROM shadow_bet
        """).fetchone()
        if row:
            total, graded, wins, losses = row
            graded = graded or 0
            wins = wins or 0
            losses = losses or 0
            pct = graded / total * 100 if total > 0 else 0
            wr = wins / (wins + losses) * 100 if (wins + losses) > 0 else 0
            print(f"  Shadow bets: {total:,} total, {graded:,} graded ({pct:.1f}%), "
                  f"W:{wins} L:{losses} ({wr:.1f}% WR)")

        # Game results
        try:
            row = conn.execute("SELECT COUNT(*) FROM game_result").fetchone()
            if row:
                print(f"  Game results stored: {row[0]:,}")
        except sqlite3.OperationalError:
            pass  # Table may not exist yet

        # Historical odds
        try:
            row = conn.execute("SELECT COUNT(*) FROM historical_odds").fetchone()
            if row:
                print(f"  Historical odds rows: {row[0]:,}")
        except sqlite3.OperationalError:
            pass

        conn.close()
    except Exception as e:
        print(f"  Error: {e}")

    print(f"\nDaily update complete.")


def main():
    parser = argparse.ArgumentParser(description="Run daily data update jobs")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    run_daily(args.dry_run)


if __name__ == "__main__":
    main()

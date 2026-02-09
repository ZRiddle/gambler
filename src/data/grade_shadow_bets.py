#!/usr/bin/env python3
"""Bulk shadow bet grading pipeline.

Grades ungraded shadow bets by fetching scores from The Odds API.
Handles rate limits, checkpointing, and batch processing.

NOTE: The Odds API scores endpoint only supports daysFrom=1..3.
      The --days-back flag controls how far back we look in the DB,
      but API calls always use daysFrom=3 (max).

Usage:
    poetry run python -m src.data.grade_shadow_bets [--sport Basketball] [--days-back 3] [--dry-run]
"""

import argparse
import os
import sqlite3
import sys
import time
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Tuple

import requests

from src.data.grader import grade_bet, GradeResult

# Config
DB_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "bet.db")
ODDS_API_KEY = os.environ.get("ODDS_API_KEY", "")
ODDS_API_BASE = "https://api.the-odds-api.com/v4"

# Sport key mapping: POD sport names -> list of The Odds API sport keys
SPORT_KEY_MAP = {
    "Basketball": [
        "basketball_nba", "basketball_ncaab", "basketball_wnba",
        "basketball_euroleague", "basketball_nbl",
    ],
    "Baseball": ["baseball_mlb"],
    "Football": ["americanfootball_nfl", "americanfootball_ncaaf"],
    "Hockey": ["icehockey_nhl"],
    "MMA": ["mma_mixed_martial_arts"],
    "Tennis": [
        "tennis_atp_australian_open", "tennis_wta_australian_open",
        "tennis_atp_french_open", "tennis_wta_french_open",
        "tennis_atp_us_open", "tennis_wta_us_open",
        "tennis_atp_wimbledon", "tennis_wta_wimbledon",
    ],
    "Soccer": [
        "soccer_epl", "soccer_germany_bundesliga", "soccer_spain_la_liga",
        "soccer_italy_serie_a", "soccer_france_ligue_one",
        "soccer_usa_mls", "soccer_mexico_ligamx",
        "soccer_brazil_campeonato", "soccer_argentina_primera_division",
        "soccer_uefa_champs_league", "soccer_uefa_europa_league",
        "soccer_turkey_super_league", "soccer_netherlands_eredivisie",
        "soccer_belgium_first_div", "soccer_portugal_primeira_liga",
        "soccer_australia_aleague",
    ],
}

# League -> specific Odds API key for more precise matching
# Keys must be substrings that match the POD league names (case-insensitive)
LEAGUE_KEY_MAP = {
    # Basketball
    "NBA": "basketball_nba",
    "NCAA": "basketball_ncaab",
    "NCAAB": "basketball_ncaab",
    "Australia NBL": "basketball_nbl",
    "Euroleague": "basketball_euroleague",
    "WNBA": "basketball_wnba",
    # American Football
    "NFL": "americanfootball_nfl",
    "NCAAF": "americanfootball_ncaaf",
    # Ice Hockey
    "NHL": "icehockey_nhl",
    "Finland Liiga": "icehockey_liiga",
    # Baseball
    "MLB": "baseball_mlb",
    # MMA
    "MMA": "mma_mixed_martial_arts",
    "UFC": "mma_mixed_martial_arts",
    # Soccer - England
    "England Premier League": "soccer_epl",
    "English Premier League": "soccer_epl",
    "EPL": "soccer_epl",
    "England Championship": "soccer_efl_champ",
    "EFL Championship": "soccer_efl_champ",
    # Soccer - Germany
    "Germany Bundesliga 3": "soccer_germany_liga3",
    "Germany Bundesliga 2": "soccer_germany_bundesliga2",
    "Germany Bundesliga": "soccer_germany_bundesliga",
    # Soccer - Spain
    "Spain Segunda Division": "soccer_spain_segunda_division",
    "Spain La Liga": "soccer_spain_la_liga",
    # Soccer - Italy
    "Italy Serie B": "soccer_italy_serie_b",
    "Italy Serie A": "soccer_italy_serie_a",
    # Soccer - France
    "France Ligue 2": "soccer_france_ligue_two",
    "France Ligue 1": "soccer_france_ligue_one",
    "France National": "soccer_france_ligue_two",  # closest match
    # Soccer - Other major
    "USA MLS": "soccer_usa_mls",
    "MLS": "soccer_usa_mls",
    "Mexico Liga MX": "soccer_mexico_ligamx",
    "Liga MX": "soccer_mexico_ligamx",
    "Mexico Liga de Expansion": "soccer_mexico_ligamx",
    "Brazil Serie A": "soccer_brazil_campeonato",
    "Brazil Campeonato": "soccer_brazil_campeonato",
    "Argentina Primera Division": "soccer_argentina_primera_division",
    "Argentina Liga Pro": "soccer_argentina_primera_division",
    "Chile Primera Division": "soccer_chile_campeonato",
    # Soccer - UEFA
    "UEFA Champions League": "soccer_uefa_champs_league",
    "Champions League": "soccer_uefa_champs_league",
    "AFC Champions League": "soccer_uefa_champs_league",  # approximate
    "UEFA Europa League": "soccer_uefa_europa_league",
    "Europa League": "soccer_uefa_europa_league",
    "CONCACAF Champions Cup": "soccer_conmebol_copa_libertadores",  # approximate
    # Soccer - Northern Europe
    "Turkey Super League": "soccer_turkey_super_league",
    "Turkey Super Lig": "soccer_turkey_super_league",
    "Netherlands Eredivisie": "soccer_netherlands_eredivisie",
    "Dutch Eredivisie": "soccer_netherlands_eredivisie",
    "Belgium First Division": "soccer_belgium_first_div",
    "Belgium Pro League": "soccer_belgium_first_div",
    "Portugal Primeira Liga": "soccer_portugal_primeira_liga",
    "Australia A-League": "soccer_australia_aleague",
    "Denmark Superliga": "soccer_denmark_superliga",
    "Greece Super League": "soccer_greece_super_league",
    "Poland Ekstraklasa": "soccer_poland_ekstraklasa",
    "Scotland Cup": "soccer_spl",
    "Scotland Premiership": "soccer_spl",
    "Ireland Premier": "soccer_league_of_ireland",
    "Switzerland Superleague": "soccer_switzerland_superleague",
    "Austria Bundesliga": "soccer_austria_bundesliga",
    "Russia Premier League": "soccer_russia_premier_league",
}

# Max daysFrom supported by The Odds API scores endpoint
MAX_DAYS_FROM = 3


def normalize_team_name(name: str) -> str:
    """Normalize team name for matching."""
    name = name.lower().strip()
    # Remove common suffixes
    for suffix in [" fc", " sc", " cf", " afc", " united", " city"]:
        if name.endswith(suffix):
            name = name[:-len(suffix)].strip()
    return name


def match_score_to_bet(
    event_name: str,
    game_start_ms: int,
    scores: List[Dict],
) -> Optional[Dict]:
    """Match a shadow bet to a score result.

    Uses bidirectional team name matching and time proximity.
    Returns the matched score dict or None.
    """
    # Parse teams from event_name ("Team A vs Team B")
    if " vs " in event_name:
        parts = event_name.split(" vs ", 1)
    elif " @ " in event_name:
        parts = event_name.split(" @ ", 1)
    else:
        return None

    if len(parts) != 2:
        return None

    team1 = normalize_team_name(parts[0])
    team2 = normalize_team_name(parts[1])

    for score in scores:
        if not score.get("completed"):
            continue

        home = normalize_team_name(score.get("home_team", ""))
        away = normalize_team_name(score.get("away_team", ""))

        # Bidirectional matching: both teams must match
        team1_matches = (team1 in home or home in team1 or
                         team1 in away or away in team1)
        team2_matches = (team2 in home or home in team2 or
                         team2 in away or away in team2)

        if not (team1_matches and team2_matches):
            continue

        # Time check: within 3 hours
        score_time = score.get("commence_time")
        if score_time:
            try:
                score_dt = datetime.fromisoformat(score_time.replace("Z", "+00:00"))
                score_ms = int(score_dt.timestamp() * 1000)
                if abs(score_ms - game_start_ms) < 3 * 60 * 60 * 1000:
                    return score
            except (ValueError, TypeError):
                pass

    return None


def extract_scores(score_data: Dict) -> Tuple[Optional[float], Optional[float]]:
    """Extract home and away scores from The Odds API score object."""
    scores_list = score_data.get("scores", [])
    if not scores_list or len(scores_list) < 2:
        return None, None

    home_team = score_data.get("home_team", "")
    away_team = score_data.get("away_team", "")

    home_score = None
    away_score = None

    for s in scores_list:
        if s.get("name") == home_team:
            home_score = float(s.get("score", 0))
        elif s.get("name") == away_team:
            away_score = float(s.get("score", 0))

    # Fallback: assume [0] = home, [1] = away
    if home_score is None and len(scores_list) >= 1:
        home_score = float(scores_list[0].get("score", 0))
    if away_score is None and len(scores_list) >= 2:
        away_score = float(scores_list[1].get("score", 0))

    return home_score, away_score


def fetch_scores(sport_key: str, days_from: int = 3) -> List[Dict]:
    """Fetch completed game scores from The Odds API.

    Note: The API only supports daysFrom=1..3. Values > 3 cause 422 errors.
    """
    if not ODDS_API_KEY:
        return []

    # Cap at API maximum
    days_from = min(days_from, MAX_DAYS_FROM)

    url = f"{ODDS_API_BASE}/sports/{sport_key}/scores"
    params = {"apiKey": ODDS_API_KEY, "daysFrom": days_from}

    try:
        resp = requests.get(url, params=params, timeout=15)
        if resp.status_code == 200:
            remaining = resp.headers.get("x-requests-remaining", "?")
            print(f"    [{sport_key}] {len(resp.json())} games, credits remaining: {remaining}")
            return resp.json()
        elif resp.status_code == 401:
            print(f"    [{sport_key}] API key invalid")
            return []
        elif resp.status_code == 429:
            print(f"    [{sport_key}] Rate limited")
            return []
        else:
            print(f"    [{sport_key}] Error: {resp.status_code}")
            return []
    except Exception as e:
        print(f"    [{sport_key}] Exception: {e}")
        return []


def get_sport_keys(sport: str, league: str) -> List[str]:
    """Get the Odds API sport keys for a given sport + league."""
    # Try league-specific mapping first
    for league_pattern, key in LEAGUE_KEY_MAP.items():
        if league_pattern.lower() in league.lower():
            return [key]

    # Fall back to sport mapping
    return SPORT_KEY_MAP.get(sport, [])


def get_ungraded_shadow_bets(conn: sqlite3.Connection, sport: str = None,
                              days_back: int = 10, limit: int = None) -> List[Dict]:
    """Get ungraded shadow bets that have passed game time."""
    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    cutoff_ms = int((datetime.now(timezone.utc) - timedelta(days=days_back)).timestamp() * 1000)

    query = """
        SELECT id, alert_id, strategy_name, sport, league, event_name,
               market, outcome, points, bet_odds, no_vig_price,
               edge_pct, hypothetical_amount, game_start_timestamp
        FROM shadow_bet
        WHERE is_graded = 0
          AND game_start_timestamp < :now
          AND game_start_timestamp >= :cutoff
    """
    params = {"now": now_ms, "cutoff": cutoff_ms}

    if sport:
        query += " AND sport = :sport"
        params["sport"] = sport

    query += " ORDER BY game_start_timestamp DESC"

    if limit:
        query += f" LIMIT {limit}"

    rows = conn.execute(query, params).fetchall()
    cols = ["id", "alert_id", "strategy_name", "sport", "league", "event_name",
            "market", "outcome", "points", "bet_odds", "no_vig_price",
            "edge_pct", "hypothetical_amount", "game_start_timestamp"]
    return [dict(zip(cols, row)) for row in rows]


def grade_and_update(conn: sqlite3.Connection, bet: Dict, home_score: float,
                     away_score: float, home_team: str, away_team: str,
                     dry_run: bool = False) -> Optional[GradeResult]:
    """Grade a shadow bet and update the database."""
    result = grade_bet(
        market=bet["market"],
        outcome=bet["outcome"],
        points=float(bet["points"] or 0),
        sport=bet["sport"],
        period="Game",  # shadow_bet doesn't store period; assume full game
        home_team=home_team,
        away_team=away_team,
        home_score=home_score,
        away_score=away_score,
        bet_odds=int(bet["bet_odds"] or -110),
        bet_amount=float(bet["hypothetical_amount"] or 10),
    )

    if result.result in ("W", "L", "P"):
        is_winner = 1 if result.result == "W" else 0
        profit = result.profit if result.result != "P" else 0.0

        if not dry_run:
            conn.execute("""
                UPDATE shadow_bet
                SET is_graded = 1,
                    is_winner = ?,
                    hypothetical_profit = ?,
                    graded_at = ?
                WHERE id = ?
            """, (is_winner, profit, datetime.now(timezone.utc).isoformat(), bet["id"]))

        return result

    return None


def run_grading(sport_filter: str = None, days_back: int = 10,
                dry_run: bool = False, limit: int = None):
    """Main grading loop."""
    if not ODDS_API_KEY:
        print("Error: ODDS_API_KEY not set")
        return

    conn = sqlite3.connect(os.path.normpath(DB_PATH))

    # Get ungraded bets
    bets = get_ungraded_shadow_bets(conn, sport_filter, days_back, limit)
    print(f"Found {len(bets)} ungraded shadow bets (past {days_back} days)")

    if not bets:
        conn.close()
        return

    if dry_run:
        print("DRY RUN -- no changes will be made\n")

    # Group by sport + league
    by_sport_league: Dict[Tuple[str, str], List[Dict]] = {}
    for bet in bets:
        key = (bet["sport"], bet["league"])
        if key not in by_sport_league:
            by_sport_league[key] = []
        by_sport_league[key].append(bet)

    print(f"{len(by_sport_league)} unique sport/league combinations\n")

    # Fetch scores and grade
    stats = {"graded": 0, "wins": 0, "losses": 0, "pushes": 0,
             "no_match": 0, "ungraded": 0, "api_calls": 0}

    # Cache scores by sport_key to avoid redundant API calls
    scores_cache: Dict[str, List[Dict]] = {}

    for (sport, league), sport_bets in sorted(by_sport_league.items()):
        sport_keys = get_sport_keys(sport, league)
        if not sport_keys:
            stats["no_match"] += len(sport_bets)
            continue

        print(f"\n{sport} / {league} ({len(sport_bets)} bets)")

        # Fetch scores for each sport key (with caching)
        all_scores = []
        for sk in sport_keys:
            if sk not in scores_cache:
                scores_cache[sk] = fetch_scores(sk, days_from=days_back)
                stats["api_calls"] += 1
                time.sleep(0.3)  # Rate limit courtesy
            all_scores.extend(scores_cache[sk])

        if not all_scores:
            print(f"    No scores available")
            stats["no_match"] += len(sport_bets)
            continue

        # Grade each bet
        batch_graded = 0
        for bet in sport_bets:
            matched = match_score_to_bet(
                bet["event_name"], bet["game_start_timestamp"], all_scores
            )
            if not matched:
                stats["no_match"] += 1
                continue

            home_score, away_score = extract_scores(matched)
            if home_score is None or away_score is None:
                stats["no_match"] += 1
                continue

            result = grade_and_update(
                conn, bet, home_score, away_score,
                matched.get("home_team", ""), matched.get("away_team", ""),
                dry_run=dry_run,
            )

            if result:
                stats["graded"] += 1
                batch_graded += 1
                if result.result == "W":
                    stats["wins"] += 1
                elif result.result == "L":
                    stats["losses"] += 1
                elif result.result == "P":
                    stats["pushes"] += 1
            else:
                stats["ungraded"] += 1

        if batch_graded > 0:
            print(f"    Graded {batch_graded}/{len(sport_bets)}")

        # Commit after each sport/league batch
        if not dry_run:
            conn.commit()

    # Final commit and close
    if not dry_run:
        conn.commit()
    conn.close()

    # Summary
    print(f"\n{'='*50}")
    print(f"Grading Summary:")
    print(f"  Total checked: {len(bets)}")
    print(f"  Graded: {stats['graded']} (W:{stats['wins']} L:{stats['losses']} P:{stats['pushes']})")
    print(f"  No match: {stats['no_match']}")
    print(f"  Ungraded (exotic): {stats['ungraded']}")
    print(f"  API calls: {stats['api_calls']}")
    if stats['wins'] + stats['losses'] > 0:
        wr = stats['wins'] / (stats['wins'] + stats['losses']) * 100
        print(f"  Win rate: {wr:.1f}%")


def main():
    parser = argparse.ArgumentParser(description="Grade ungraded shadow bets")
    parser.add_argument("--sport", type=str, help="Filter by sport name")
    parser.add_argument("--days-back", type=int, default=3,
                        help="How many days back to look (API max is 3)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Show what would be done")
    parser.add_argument("--limit", type=int, help="Max bets to process")
    args = parser.parse_args()

    run_grading(args.sport, args.days_back, args.dry_run, args.limit)


if __name__ == "__main__":
    main()

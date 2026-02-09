#!/usr/bin/env python3
"""
Backfill CLV data for historical bets using The Odds API.

This script fetches historical odds snapshots and matches them to our bets
to calculate CLV (Closing Line Value).

Usage:
    python scripts/backfill_clv.py [--dry-run] [--limit 100] [--sport basketball_nba]
"""

import argparse
import os
import sys
import time
from datetime import datetime, timezone, timedelta
import re
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import sqlite3
import requests

# Config
DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'bet.db')
ODDS_API_KEY = os.environ.get("ODDS_API_KEY", "")
ODDS_API_BASE = "https://api.the-odds-api.com/v4"

# Sport mapping: POD sport name -> list of Odds API sport keys
SPORT_MAP = {
    "Basketball": ["basketball_nba", "basketball_ncaab", "basketball_nbl"],
    "Football": ["americanfootball_nfl", "americanfootball_ncaaf"],
    "Baseball": ["baseball_mlb"],
    "Hockey": ["icehockey_nhl"],
    "Soccer": [
        "soccer_epl", "soccer_spain_la_liga", "soccer_germany_bundesliga",
        "soccer_italy_serie_a", "soccer_france_ligue_one", "soccer_usa_mls",
        "soccer_mexico_ligamx", "soccer_brazil_campeonato", "soccer_argentina_primera_division",
        "soccer_uefa_champs_league", "soccer_uefa_europa_league"
    ],
    "Tennis": ["tennis_atp_aus_open", "tennis_wta_aus_open"],
    "MMA": ["mma_mixed_martial_arts"],
}

# League-specific mappings for more precise matching
LEAGUE_MAP = {
    "NBA": "basketball_nba",
    "NCAA": "basketball_ncaab",
    "NCAAB": "basketball_ncaab",
    "Australia NBL": "basketball_nbl",
    "Germany Bundesliga": "basketball_euroleague",  # Approximate
    "NFL": "americanfootball_nfl",
    "NCAAF": "americanfootball_ncaaf",
    "NHL": "icehockey_nhl",
    "MLB": "baseball_mlb",
    "England Premier League": "soccer_epl",
    "EPL": "soccer_epl",
    "Spain La Liga": "soccer_spain_la_liga",
    "Germany Bundesliga": "soccer_germany_bundesliga",
    "Italy Serie A": "soccer_italy_serie_a",
    "France Ligue 1": "soccer_france_ligue_one",
    "MLS": "soccer_usa_mls",
    "Champions League": "soccer_uefa_champs_league",
    "Europa League": "soccer_uefa_europa_league",
}


def get_odds_api_sport(pod_sport: str, pod_league: str) -> Optional[str]:
    """Map POD sport/league to Odds API sport key."""
    # Try league-specific mapping first
    if pod_league in LEAGUE_MAP:
        return LEAGUE_MAP[pod_league]
    
    # Fall back to sport mapping (return first match)
    if pod_sport in SPORT_MAP:
        return SPORT_MAP[pod_sport][0]
    
    return None


def fetch_historical_odds(sport_key: str, date: str, markets: str = "h2h,spreads,totals") -> Optional[Dict]:
    """
    Fetch historical odds snapshot from The Odds API.
    
    Args:
        sport_key: Odds API sport key (e.g., 'basketball_nba')
        date: ISO date string (e.g., '2024-10-30T12:00:00Z')
        markets: Comma-separated market types
    
    Returns:
        API response dict or None on error
    """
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
        if resp.status_code == 200:
            data = resp.json()
            # Check remaining quota
            remaining = resp.headers.get('x-requests-remaining', 'unknown')
            used = resp.headers.get('x-requests-used', 'unknown')
            print(f"    API quota: {remaining} remaining, {used} used")
            return data
        elif resp.status_code == 422:
            print(f"    ⚠️  No historical data for {sport_key} on {date}")
            return None
        else:
            print(f"    ❌ API error {resp.status_code}: {resp.text[:200]}")
            return None
    except Exception as e:
        print(f"    ❌ Request failed: {e}")
        return None


def normalize_team_name(name: str) -> str:
    """Normalize team name for matching."""
    # Remove common suffixes and normalize
    name = name.lower().strip()
    for suffix in [" fc", " sc", " cf", " afc", " united", " city"]:
        name = name.replace(suffix, "")
    
    # Common abbreviation expansions
    abbreviations = {
        "golden st": "golden state",
        "la ": "los angeles ",
        "ny ": "new york ",
        "okc ": "oklahoma city ",
        "nola": "new orleans",
        "phx": "phoenix",
        "philly": "philadelphia",
        "san fran": "san francisco",
        "adelaide ers": "adelaide 36ers",
        "illawarra": "illawarra hawks",
    }
    for abbrev, full in abbreviations.items():
        name = name.replace(abbrev, full)
    
    return name


def match_event(event_name: str, api_events: List[Dict]) -> Optional[Dict]:
    """
    Match our event name to an Odds API event.
    
    Args:
        event_name: Our event name (e.g., "Indiana Pacers vs Houston Rockets")
        api_events: List of events from Odds API
    
    Returns:
        Matched event dict or None
    """
    # Parse our event name
    if " vs " in event_name:
        parts = event_name.split(" vs ")
    elif " @ " in event_name:
        parts = event_name.split(" @ ")
    else:
        return None
    
    if len(parts) != 2:
        return None
    
    team1 = normalize_team_name(parts[0])
    team2 = normalize_team_name(parts[1])
    
    for event in api_events:
        home = normalize_team_name(event.get("home_team", ""))
        away = normalize_team_name(event.get("away_team", ""))
        
        # Check if both teams match (in either order)
        if (team1 in home or home in team1) and (team2 in away or away in team2):
            return event
        if (team2 in home or home in team2) and (team1 in away or away in team1):
            return event
    
    return None


def extract_closing_odds(event: Dict, market: str, outcome: str, points: float) -> Optional[int]:
    """
    Extract the closing odds for a specific bet from event data.
    
    Args:
        event: Odds API event object
        market: Market type (MoneyLine, Spread, Total)
        outcome: Team/side name
        points: Spread/total points (0 for moneyline)
    
    Returns:
        American odds or None
    """
    bookmakers = event.get("bookmakers", [])
    if not bookmakers:
        return None
    
    # Use Pinnacle if available, otherwise first bookmaker
    pinnacle = next((b for b in bookmakers if b["key"] == "pinnacle"), None)
    book = pinnacle or bookmakers[0]
    
    market_lower = market.lower()
    outcome_lower = outcome.lower()
    
    for mkt in book.get("markets", []):
        mkt_key = mkt.get("key", "")
        
        if market_lower == "moneyline" and mkt_key == "h2h":
            for o in mkt.get("outcomes", []):
                if normalize_team_name(o["name"]) in outcome_lower or outcome_lower in normalize_team_name(o["name"]):
                    return o.get("price")
        
        elif market_lower == "spread" and mkt_key == "spreads":
            for o in mkt.get("outcomes", []):
                o_name = normalize_team_name(o["name"])
                o_points = o.get("point", 0)
                if (o_name in outcome_lower or outcome_lower in o_name) and abs(o_points - points) < 0.5:
                    return o.get("price")
        
        elif market_lower == "total" and mkt_key == "totals":
            for o in mkt.get("outcomes", []):
                o_name = o.get("name", "").lower()
                o_points = o.get("point", 0)
                if abs(o_points - points) < 0.5:
                    if "over" in outcome_lower and o_name == "over":
                        return o.get("price")
                    elif "under" in outcome_lower and o_name == "under":
                        return o.get("price")
    
    return None


def american_to_prob(odds: int) -> float:
    """Convert American odds to implied probability."""
    if odds > 0:
        return 100 / (odds + 100)
    else:
        return abs(odds) / (abs(odds) + 100)


def calculate_clv(bet_odds: int, closing_odds: int) -> float:
    """Calculate CLV percentage."""
    bet_prob = american_to_prob(bet_odds)
    close_prob = american_to_prob(closing_odds)
    return (close_prob - bet_prob) * 100


def get_bets_to_backfill(conn, limit: int = None, sport_filter: str = None) -> List[Tuple]:
    """Get bets that need CLV backfill."""
    query = """
        SELECT 
            b.id,
            b.odds as bet_odds,
            s.name as sport,
            pa.league,
            pa.event_name,
            pa.market,
            pa.outcome,
            pa.points,
            datetime(pa.game_start_timestamp/1000, 'unixepoch') as game_start_utc,
            date(pa.game_start_timestamp/1000, 'unixepoch') as game_date
        FROM bet b
        JOIN pod_alert pa ON b.alert_id = pa.id
        JOIN sport s ON pa.sport_id = s.id
        WHERE b.closing_odds IS NULL
          AND b.status IN ('SUCCESS', 'PLACED', 'CONFIRMED')
    """
    
    params = []
    if sport_filter:
        query += " AND s.name = ?"
        params.append(sport_filter)
    
    query += " ORDER BY pa.game_start_timestamp DESC"
    
    if limit:
        query += f" LIMIT {limit}"
    
    return conn.execute(query, params).fetchall()


def update_bet_clv(conn, bet_id: int, closing_odds: int, dry_run: bool = False):
    """Update a bet with closing odds and CLV."""
    if dry_run:
        return
    
    now_ts = int(time.time())
    conn.execute("""
        UPDATE bet 
        SET closing_odds = ?, closing_timestamp = ?, clv_captured = 1
        WHERE id = ?
    """, (closing_odds, now_ts, bet_id))


def main():
    parser = argparse.ArgumentParser(description='Backfill CLV data from The Odds API')
    parser.add_argument('--dry-run', action='store_true', help='Show what would be done')
    parser.add_argument('--limit', type=int, help='Limit number of bets to process')
    parser.add_argument('--sport', type=str, help='Filter by sport name (e.g., Basketball)')
    args = parser.parse_args()
    
    if not ODDS_API_KEY:
        print("❌ Error: ODDS_API_KEY environment variable not set")
        sys.exit(1)
    
    conn = sqlite3.connect(DB_PATH)
    
    bets = get_bets_to_backfill(conn, args.limit, args.sport)
    print(f"📊 Found {len(bets)} bets to backfill")
    
    if args.dry_run:
        print("🔍 DRY RUN - no changes will be made\n")
    
    # Group bets by date and sport for efficient API calls
    date_sport_bets = {}
    for bet in bets:
        bet_id, bet_odds, sport, league, event_name, market, outcome, points, game_start, game_date = bet
        key = (game_date, sport, league)
        if key not in date_sport_bets:
            date_sport_bets[key] = []
        date_sport_bets[key].append(bet)
    
    print(f"📅 {len(date_sport_bets)} unique date/sport/league combinations\n")
    
    # Process each date/sport combination
    updated = 0
    skipped = 0
    api_cache = {}
    
    for (game_date, sport, league), group_bets in date_sport_bets.items():
        api_sport = get_odds_api_sport(sport, league)
        if not api_sport:
            print(f"⚠️  No API mapping for {sport}/{league} - skipping {len(group_bets)} bets")
            skipped += len(group_bets)
            continue
        
        # Create timestamp just before the earliest game in this group
        # The historical API returns the next snapshot after the given time
        # So we query for ~1 hour before game time to get closing odds
        earliest_game = min(b[8] for b in group_bets)  # game_start_utc is index 8
        # Parse the datetime and subtract 1 hour
        try:
            game_dt = datetime.fromisoformat(earliest_game.replace(' ', 'T') + '+00:00')
            query_dt = game_dt - timedelta(hours=1)
            date_str = query_dt.strftime('%Y-%m-%dT%H:%M:%SZ')
        except:
            date_str = f"{game_date}T12:00:00Z"
        cache_key = (api_sport, date_str)
        
        print(f"📥 {game_date} | {sport} ({league}) | {len(group_bets)} bets | API: {api_sport}")
        
        # Fetch from cache or API
        if cache_key in api_cache:
            data = api_cache[cache_key]
            print("    (cached)")
        else:
            data = fetch_historical_odds(api_sport, date_str)
            api_cache[cache_key] = data
            time.sleep(0.5)  # Rate limit
        
        if not data or "data" not in data:
            print(f"    ❌ No data returned")
            skipped += len(group_bets)
            continue
        
        events = data.get("data", [])
        print(f"    Found {len(events)} events in API response")
        
        # Match each bet to an event
        for bet in group_bets:
            bet_id, bet_odds, _, _, event_name, market, outcome, points, _, _ = bet
            points_float = float(points) if points else 0
            
            matched_event = match_event(event_name, events)
            if not matched_event:
                print(f"    ⚠️  Bet #{bet_id}: No match for '{event_name}'")
                skipped += 1
                continue
            
            closing_odds = extract_closing_odds(matched_event, market, outcome, points_float)
            if closing_odds:
                clv = calculate_clv(bet_odds, closing_odds)
                clv_str = f"+{clv:.1f}%" if clv > 0 else f"{clv:.1f}%"
                print(f"    ✅ Bet #{bet_id}: {event_name} | {market} | {bet_odds} → {closing_odds} | CLV: {clv_str}")
                update_bet_clv(conn, bet_id, closing_odds, args.dry_run)
                updated += 1
            else:
                print(f"    ⚠️  Bet #{bet_id}: No odds for {market} {outcome} @ {points}")
                skipped += 1
    
    if not args.dry_run:
        conn.commit()
    conn.close()
    
    print(f"\n{'='*50}")
    print(f"✅ Backfill complete!")
    print(f"   Updated: {updated}")
    print(f"   Skipped: {skipped}")
    print(f"   Total: {len(bets)}")


if __name__ == '__main__':
    main()

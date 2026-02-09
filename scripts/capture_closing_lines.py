#!/usr/bin/env python3
"""
Capture closing lines for bets starting soon.

Run every 5 minutes via cron to capture the closing line before games start.
CLV (Closing Line Value) is THE metric for proving betting edge.

FEATURES:
- Captures closing lines for games starting in next N minutes (primary)
- Fallback: Also captures for games that started recently but we missed (last 60 min)
- Handles both real bets and shadow bets

Usage:
    python scripts/capture_closing_lines.py [--dry-run] [--minutes 15] [--fallback-minutes 60]
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import sqlite3

from src.pod.core import PodScraper

# POD API config
EVENT_URL = 'https://www.pinnacleoddsdropper.com/api/trpc/events.getEvent?batch=1&input=%7B%220%22%3A%7B%22json%22%3A%22events%3A{event_id}%22%7D%7D'
DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'bet.db')

# Global scraper instance
_scraper = None


def get_scraper() -> PodScraper:
    """Get or create POD scraper with valid session."""
    global _scraper
    if _scraper is None:
        _scraper = PodScraper()
    return _scraper


def fetch_event_odds(event_id: int, scraper: PodScraper) -> dict:
    """Fetch current odds for an event from POD API."""
    url = EVENT_URL.format(event_id=event_id)
    
    try:
        resp = scraper.scraper.get(url, timeout=10)
        if resp.status_code == 200:
            return resp.json()
        elif resp.status_code == 401:
            # Try refreshing session
            print(f"  🔄 Refreshing POD session...")
            try:
                scraper.refresh_session()
                resp = scraper.scraper.get(url, timeout=10)
                if resp.status_code == 200:
                    return resp.json()
            except Exception as e:
                print(f"  ❌ Session refresh failed: {e}")
            print(f"  ❌ API error {resp.status_code} for event {event_id}")
            return None
        else:
            print(f"  ❌ API error {resp.status_code} for event {event_id}")
            return None
    except Exception as e:
        print(f"  ❌ Request failed for event {event_id}: {e}")
        return None


def decimal_to_american(decimal_odds: float) -> int:
    """Convert decimal odds to American odds."""
    if decimal_odds >= 2.0:
        return int(round((decimal_odds - 1) * 100))
    else:
        return int(round(-100 / (decimal_odds - 1)))


def extract_line_odds(event_data: dict, market: str, outcome: str, points: str) -> int:
    """Extract odds for a specific line from event data."""
    try:
        # POD response format: [{"result": {"data": {"json": {"document": {"value": {...}}}}}}]
        if not event_data or len(event_data) == 0:
            return None
        
        doc = event_data[0].get('result', {}).get('data', {}).get('json', {}).get('document', {})
        event = doc.get('value', {})
        if not event:
            return None
        
        home_team = event.get('home', '').lower()
        away_team = event.get('away', '').lower()
        periods = event.get('periods', {})
        
        # Use full game period (num_0)
        period = periods.get('num_0', {})
        if not period:
            return None
        
        # Determine if outcome is home or away
        outcome_lower = outcome.lower()
        is_home = any(word in outcome_lower for word in home_team.split()) if home_team else False
        is_away = any(word in outcome_lower for word in away_team.split()) if away_team else False
        
        market_lower = market.lower()
        
        if market_lower == 'moneyline':
            ml = period.get('money_line', {})
            if is_home and ml.get('home'):
                return decimal_to_american(ml['home'])
            elif is_away and ml.get('away'):
                return decimal_to_american(ml['away'])
        
        elif market_lower == 'spread' or market_lower == 'set spread':
            spreads = period.get('spreads', {})
            points_float = float(points) if points else 0
            
            for hdp_key, spread_data in spreads.items():
                hdp = spread_data.get('hdp', 0)
                # For spreads, match the handicap value
                # Home spread is negative of stored hdp for home team
                if is_home:
                    if abs(hdp - (-points_float)) < 0.1:  # Home gets the negative handicap
                        return decimal_to_american(spread_data['home'])
                elif is_away:
                    if abs(hdp - (-points_float)) < 0.1:  # Away gets inverse
                        return decimal_to_american(spread_data['away'])
        
        elif market_lower == 'total':
            totals = period.get('totals', {})
            points_float = float(points) if points else 0
            
            for pts_key, total_data in totals.items():
                pts = total_data.get('points', 0)
                if abs(pts - points_float) < 0.1:
                    if 'over' in outcome_lower:
                        return decimal_to_american(total_data['over'])
                    elif 'under' in outcome_lower:
                        return decimal_to_american(total_data['under'])
        
        return None
    except Exception as e:
        print(f"  ⚠️  Parse error: {e}")
        return None


def get_bets_starting_soon(conn, minutes_ahead: int = 15) -> list:
    """Get real bets where game starts within next N minutes."""
    now_ms = int(time.time() * 1000)
    window_end_ms = now_ms + (minutes_ahead * 60 * 1000)
    
    query = """
        SELECT 
            b.id,
            b.odds as bet_odds,
            pa.pod_event_id,
            pa.market,
            pa.outcome,
            pa.points,
            pa.event_name,
            pa.game_start_timestamp,
            'upcoming' as window_type
        FROM bet b
        JOIN pod_alert pa ON b.alert_id = pa.id
        WHERE b.closing_odds IS NULL
          AND b.status IN ('PLACED', 'SUCCESS', 'CONFIRMED')
          AND pa.game_start_timestamp > ?
          AND pa.game_start_timestamp <= ?
        ORDER BY pa.game_start_timestamp ASC
    """
    
    cursor = conn.execute(query, (now_ms, window_end_ms))
    return cursor.fetchall()


def get_bets_recently_started(conn, minutes_back: int = 60) -> list:
    """Get real bets where game started recently but we missed CLV capture (fallback)."""
    now_ms = int(time.time() * 1000)
    window_start_ms = now_ms - (minutes_back * 60 * 1000)
    
    query = """
        SELECT 
            b.id,
            b.odds as bet_odds,
            pa.pod_event_id,
            pa.market,
            pa.outcome,
            pa.points,
            pa.event_name,
            pa.game_start_timestamp,
            'fallback' as window_type
        FROM bet b
        JOIN pod_alert pa ON b.alert_id = pa.id
        WHERE b.closing_odds IS NULL
          AND b.status IN ('PLACED', 'SUCCESS', 'CONFIRMED')
          AND pa.game_start_timestamp >= ?
          AND pa.game_start_timestamp <= ?
        ORDER BY pa.game_start_timestamp DESC
    """
    
    cursor = conn.execute(query, (window_start_ms, now_ms))
    return cursor.fetchall()


def get_shadow_bets_starting_soon(conn, minutes_ahead: int = 15) -> list:
    """Get shadow bets where game starts within next N minutes."""
    now_ms = int(time.time() * 1000)
    window_end_ms = now_ms + (minutes_ahead * 60 * 1000)
    
    query = """
        SELECT 
            sb.id,
            CASE WHEN sb.bet_odds != 0 THEN sb.bet_odds ELSE pa.change_to END as bet_odds,
            pa.pod_event_id,
            sb.market,
            sb.outcome,
            sb.points,
            sb.event_name,
            sb.game_start_timestamp,
            'upcoming' as window_type
        FROM shadow_bet sb
        JOIN pod_alert pa ON sb.alert_id = pa.id
        WHERE sb.closing_odds IS NULL
          AND sb.game_start_timestamp > ?
          AND sb.game_start_timestamp <= ?
        ORDER BY sb.game_start_timestamp ASC
    """
    
    cursor = conn.execute(query, (now_ms, window_end_ms))
    return cursor.fetchall()


def get_shadow_bets_recently_started(conn, minutes_back: int = 60) -> list:
    """Get shadow bets where game started recently but we missed CLV capture (fallback)."""
    now_ms = int(time.time() * 1000)
    window_start_ms = now_ms - (minutes_back * 60 * 1000)
    
    query = """
        SELECT 
            sb.id,
            CASE WHEN sb.bet_odds != 0 THEN sb.bet_odds ELSE pa.change_to END as bet_odds,
            pa.pod_event_id,
            sb.market,
            sb.outcome,
            sb.points,
            sb.event_name,
            sb.game_start_timestamp,
            'fallback' as window_type
        FROM shadow_bet sb
        JOIN pod_alert pa ON sb.alert_id = pa.id
        WHERE sb.closing_odds IS NULL
          AND sb.game_start_timestamp >= ?
          AND sb.game_start_timestamp <= ?
        ORDER BY sb.game_start_timestamp DESC
    """
    
    cursor = conn.execute(query, (window_start_ms, now_ms))
    return cursor.fetchall()


def update_bet_closing_odds(conn, bet_id: int, closing_odds: int, dry_run: bool = False):
    """Update closing odds for a real bet."""
    if dry_run:
        print(f"  [DRY RUN] Would update bet {bet_id} with closing_odds={closing_odds}")
        return
    
    now_ts = int(time.time())
    conn.execute("""
        UPDATE bet 
        SET closing_odds = ?, closing_timestamp = ?, clv_captured = 1
        WHERE id = ?
    """, (closing_odds, now_ts, bet_id))


def update_shadow_bet_closing_odds(conn, bet_id: int, closing_odds: int, bet_odds: int, dry_run: bool = False):
    """Update closing odds and CLV for a shadow bet."""
    clv_pct = None
    if bet_odds and closing_odds and bet_odds != 0:
        bet_prob = american_to_prob(bet_odds)
        close_prob = american_to_prob(closing_odds)
        clv_pct = (close_prob - bet_prob) * 100
    
    if dry_run:
        clv_str = f"{clv_pct:.2f}%" if clv_pct is not None else "N/A"
        print(f"  [DRY RUN] Would update shadow_bet {bet_id} with closing_odds={closing_odds}, clv_pct={clv_str}")
        return
    
    conn.execute("""
        UPDATE shadow_bet 
        SET closing_odds = ?, clv_pct = ?
        WHERE id = ?
    """, (closing_odds, clv_pct, bet_id))


def american_to_prob(odds: int) -> float:
    """Convert American odds to implied probability."""
    if odds > 0:
        return 100 / (odds + 100)
    else:
        return abs(odds) / (abs(odds) + 100)


def calculate_clv(bet_odds: int, closing_odds: int) -> float:
    """Calculate CLV percentage."""
    if not bet_odds or not closing_odds:
        return None
    bet_prob = american_to_prob(bet_odds)
    close_prob = american_to_prob(closing_odds)
    return (close_prob - bet_prob) * 100


def process_bets(bets: list, conn, scraper, event_cache: dict, dry_run: bool, bet_type: str = "bet") -> int:
    """Process a list of bets and capture closing odds. Returns count of updated bets."""
    updated = 0
    
    for bet in bets:
        bet_id, bet_odds, pod_event_id, market, outcome, points, event_name, game_start, window_type = bet
        
        # Fetch event odds (with caching)
        if pod_event_id not in event_cache:
            event_cache[pod_event_id] = fetch_event_odds(pod_event_id, scraper)
            time.sleep(0.3)  # Rate limit
        
        event_data = event_cache[pod_event_id]
        if not event_data:
            continue
        
        closing_odds = extract_line_odds(event_data, market, outcome, points)
        if closing_odds:
            clv = calculate_clv(bet_odds, closing_odds)
            clv_str = f"+{clv:.1f}%" if clv and clv > 0 else f"{clv:.1f}%" if clv else "N/A"
            window_flag = " [FALLBACK]" if window_type == 'fallback' else ""
            print(f"  ✅ {bet_type.title()} #{bet_id}: {event_name} | {market} {outcome} | {bet_odds} → {closing_odds} | CLV: {clv_str}{window_flag}")
            
            if bet_type == "bet":
                update_bet_closing_odds(conn, bet_id, closing_odds, dry_run)
            else:
                update_shadow_bet_closing_odds(conn, bet_id, closing_odds, bet_odds, dry_run)
            updated += 1
        else:
            print(f"  ⚠️  {bet_type.title()} #{bet_id}: {event_name} | {market} {outcome} | Line not found")
    
    return updated


def main():
    parser = argparse.ArgumentParser(description='Capture closing lines for CLV tracking')
    parser.add_argument('--dry-run', action='store_true', help='Show what would be done without updating')
    parser.add_argument('--minutes', type=int, default=15, help='Minutes ahead to look for games (default: 15)')
    parser.add_argument('--fallback-minutes', type=int, default=60, help='Minutes back to look for missed games (default: 60)')
    args = parser.parse_args()
    
    print(f"🎯 CLV Capture - Looking for games starting in next {args.minutes} minutes")
    print(f"   Fallback window: games started in past {args.fallback_minutes} minutes")
    print(f"   Time: {datetime.now(timezone.utc).isoformat()}")
    
    scraper = get_scraper()
    conn = sqlite3.connect(DB_PATH)
    event_cache = {}
    
    # ============================================
    # REAL BETS
    # ============================================
    
    # Upcoming real bets
    bets_upcoming = get_bets_starting_soon(conn, args.minutes)
    # Fallback: recently started real bets we missed
    bets_fallback = get_bets_recently_started(conn, args.fallback_minutes)
    
    all_real_bets = bets_upcoming + bets_fallback
    print(f"\n📊 Real bets starting soon: {len(bets_upcoming)}")
    if bets_fallback:
        print(f"   + {len(bets_fallback)} fallback (recently started, missed capture)")
    
    updated_bets = process_bets(all_real_bets, conn, scraper, event_cache, args.dry_run, "bet")
    
    # ============================================
    # SHADOW BETS
    # ============================================
    
    # Upcoming shadow bets
    shadow_upcoming = get_shadow_bets_starting_soon(conn, args.minutes)
    # Fallback: recently started shadow bets we missed
    shadow_fallback = get_shadow_bets_recently_started(conn, args.fallback_minutes)
    
    all_shadow_bets = shadow_upcoming + shadow_fallback
    print(f"\n📊 Shadow bets starting soon: {len(shadow_upcoming)}")
    if shadow_fallback:
        print(f"   + {len(shadow_fallback)} fallback (recently started, missed capture)")
    
    updated_shadow = process_bets(all_shadow_bets, conn, scraper, event_cache, args.dry_run, "shadow")
    
    # ============================================
    # COMMIT & SUMMARY
    # ============================================
    
    if not args.dry_run:
        conn.commit()
    conn.close()
    
    print(f"\n✅ Done! Updated {updated_bets} bets, {updated_shadow} shadow bets")


if __name__ == '__main__':
    main()

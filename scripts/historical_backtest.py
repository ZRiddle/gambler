#!/usr/bin/env python3
"""
Historical Odds Backtester

Pull historical odds data from The Odds API and backtest POD-style strategies.
Tests whether betting against soft books when they diverge from Pinnacle would've been profitable.

Usage:
    python scripts/historical_backtest.py --sport basketball_nba --days 30
"""

import argparse
import os
import sys
import json
import requests
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
import sqlite3

# API Configuration
API_KEY = os.environ.get("ODDS_API_KEY", "")
BASE_URL = "https://api.the-odds-api.com/v4"

# Sharp vs Soft books (must match API keys exactly)
SHARP_BOOKS = ["pinnacle"]  # Reference sharp line
SOFT_BOOKS = ["betonlineag", "bovada", "betmgm", "draftkings", "fanduel", "mybookieag", "betus", "everygame"]

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'bet.db')


@dataclass
class OddsSnapshot:
    """A snapshot of odds at a point in time."""
    timestamp: str
    event_id: str
    home_team: str
    away_team: str
    commence_time: str
    sport: str
    bookmaker: str
    market: str
    outcome: str
    price: float
    point: Optional[float] = None


@dataclass
class BettingOpportunity:
    """A detected +EV betting opportunity."""
    timestamp: str
    event_id: str
    matchup: str
    market: str
    outcome: str
    sharp_price: float
    soft_book: str
    soft_price: float
    edge_pct: float
    point: Optional[float] = None


def american_to_decimal(american: int) -> float:
    """Convert American odds to decimal."""
    if american > 0:
        return (american / 100) + 1
    else:
        return (100 / abs(american)) + 1


def decimal_to_implied_prob(decimal_odds: float) -> float:
    """Convert decimal odds to implied probability."""
    return 1 / decimal_odds


def calculate_edge(sharp_price: int, soft_price: int) -> float:
    """
    Calculate edge percentage.
    Positive = soft book offering better odds than sharp book implies.
    """
    sharp_decimal = american_to_decimal(sharp_price)
    soft_decimal = american_to_decimal(soft_price)
    
    sharp_prob = decimal_to_implied_prob(sharp_decimal)
    # Edge = (soft_decimal * sharp_prob) - 1
    ev = (soft_decimal * sharp_prob) - 1
    return ev * 100  # Return as percentage


def fetch_historical_odds(sport: str, date: str, markets: str = "h2h,spreads,totals") -> Dict:
    """Fetch historical odds snapshot from The Odds API."""
    if not API_KEY:
        print("ERROR: ODDS_API_KEY not set")
        sys.exit(1)
    
    url = f"{BASE_URL}/historical/sports/{sport}/odds"
    params = {
        "apiKey": API_KEY,
        "regions": "us,us2,eu",  # Include EU to get Pinnacle
        "markets": markets,
        "oddsFormat": "american",
        "date": date,
    }
    
    response = requests.get(url, params=params)
    if response.status_code != 200:
        print(f"API Error: {response.status_code} - {response.text}")
        return {}
    
    return response.json()


def fetch_historical_events(sport: str, date: str) -> Dict:
    """Fetch historical events list."""
    url = f"{BASE_URL}/historical/sports/{sport}/events"
    params = {
        "apiKey": API_KEY,
        "date": date,
    }
    
    response = requests.get(url, params=params)
    if response.status_code != 200:
        print(f"API Error: {response.status_code}")
        return {}
    
    return response.json()


def fetch_event_scores(sport: str, days_from: int = 3) -> Dict:
    """Fetch recent event scores for grading."""
    url = f"{BASE_URL}/sports/{sport}/scores"
    params = {
        "apiKey": API_KEY,
        "daysFrom": days_from,
    }
    
    response = requests.get(url, params=params)
    if response.status_code != 200:
        print(f"API Error: {response.status_code}")
        return {}
    
    return response.json()


def parse_odds_snapshot(data: Dict, sport: str) -> List[OddsSnapshot]:
    """Parse API response into OddsSnapshot objects."""
    snapshots = []
    
    if not data or "data" not in data:
        return snapshots
    
    timestamp = data.get("timestamp", "")
    
    for event in data.get("data", []):
        event_id = event.get("id", "")
        home_team = event.get("home_team", "")
        away_team = event.get("away_team", "")
        commence_time = event.get("commence_time", "")
        
        for bookmaker in event.get("bookmakers", []):
            book_key = bookmaker.get("key", "")
            
            for market in bookmaker.get("markets", []):
                market_key = market.get("key", "")
                
                for outcome in market.get("outcomes", []):
                    snapshots.append(OddsSnapshot(
                        timestamp=timestamp,
                        event_id=event_id,
                        home_team=home_team,
                        away_team=away_team,
                        commence_time=commence_time,
                        sport=sport,
                        bookmaker=book_key,
                        market=market_key,
                        outcome=outcome.get("name", ""),
                        price=outcome.get("price", 0),
                        point=outcome.get("point"),
                    ))
    
    return snapshots


def find_opportunities(snapshots: List[OddsSnapshot], min_edge: float = 3.0, max_edge: float = 50.0) -> List[BettingOpportunity]:
    """Find +EV opportunities where soft books diverge from Pinnacle."""
    opportunities = []
    
    # Group by event + market + outcome + point
    grouped = {}
    for snap in snapshots:
        key = (snap.event_id, snap.market, snap.outcome, snap.point)
        if key not in grouped:
            grouped[key] = {"sharp": None, "soft": []}
        
        if snap.bookmaker in SHARP_BOOKS:
            grouped[key]["sharp"] = snap
        elif snap.bookmaker in SOFT_BOOKS:
            grouped[key]["soft"].append(snap)
    
    # Find opportunities
    for key, data in grouped.items():
        sharp = data["sharp"]
        if not sharp:
            continue
        
        for soft in data["soft"]:
            edge = calculate_edge(int(sharp.price), int(soft.price))
            
            # Filter: min_edge <= edge <= max_edge (filters stale/live betting noise)
            if min_edge <= edge <= max_edge:
                opportunities.append(BettingOpportunity(
                    timestamp=sharp.timestamp,
                    event_id=sharp.event_id,
                    matchup=f"{sharp.away_team} @ {sharp.home_team}",
                    market=sharp.market,
                    outcome=sharp.outcome,
                    sharp_price=sharp.price,
                    soft_book=soft.bookmaker,
                    soft_price=soft.price,
                    edge_pct=edge,
                    point=sharp.point,
                ))
    
    return opportunities


def run_backtest(sport: str, start_date: datetime, end_date: datetime, 
                 min_edge: float = 3.0, sample_interval_hours: int = 6) -> Dict:
    """
    Run a historical backtest.
    
    Samples odds at regular intervals and identifies opportunities.
    """
    print(f"\n{'='*70}")
    print(f"📊 HISTORICAL BACKTEST: {sport.upper()}")
    print(f"{'='*70}")
    print(f"Period: {start_date.date()} to {end_date.date()}")
    print(f"Min Edge: {min_edge}%")
    print(f"Sample Interval: {sample_interval_hours} hours")
    print()
    
    all_opportunities = []
    current = start_date
    samples_checked = 0
    api_calls = 0
    
    while current <= end_date:
        date_str = current.strftime("%Y-%m-%dT%H:%M:%SZ")
        print(f"  Fetching: {date_str}...", end=" ", flush=True)
        
        data = fetch_historical_odds(sport, date_str)
        api_calls += 1
        
        if data:
            snapshots = parse_odds_snapshot(data, sport)
            opps = find_opportunities(snapshots, min_edge, max_edge=30.0)  # Cap at 30% to filter noise
            all_opportunities.extend(opps)
            print(f"✓ {len(snapshots)} lines, {len(opps)} opportunities")
        else:
            print("✗ No data")
        
        samples_checked += 1
        current += timedelta(hours=sample_interval_hours)
        
        # Rate limiting
        if api_calls >= 10:
            print(f"\n  ⚠️  Pausing after {api_calls} API calls (rate limit protection)")
            break
    
    # Summary
    print(f"\n{'='*70}")
    print("📈 BACKTEST RESULTS")
    print(f"{'='*70}")
    print(f"Samples checked: {samples_checked}")
    print(f"API calls used: {api_calls}")
    print(f"Total opportunities found: {len(all_opportunities)}")
    
    if all_opportunities:
        # Group by soft book
        by_book = {}
        for opp in all_opportunities:
            if opp.soft_book not in by_book:
                by_book[opp.soft_book] = []
            by_book[opp.soft_book].append(opp)
        
        print(f"\nOpportunities by book:")
        for book, opps in sorted(by_book.items(), key=lambda x: -len(x[1])):
            avg_edge = sum(o.edge_pct for o in opps) / len(opps)
            print(f"  {book:15} {len(opps):4} opps | avg edge: {avg_edge:.2f}%")
        
        # Group by market
        by_market = {}
        for opp in all_opportunities:
            if opp.market not in by_market:
                by_market[opp.market] = []
            by_market[opp.market].append(opp)
        
        print(f"\nOpportunities by market:")
        for market, opps in sorted(by_market.items(), key=lambda x: -len(x[1])):
            avg_edge = sum(o.edge_pct for o in opps) / len(opps)
            print(f"  {market:15} {len(opps):4} opps | avg edge: {avg_edge:.2f}%")
        
        # Show sample opportunities
        print(f"\nSample opportunities (top 10 by edge):")
        sorted_opps = sorted(all_opportunities, key=lambda x: -x.edge_pct)[:10]
        for opp in sorted_opps:
            point_str = f" {opp.point:+.1f}" if opp.point else ""
            print(f"  {opp.matchup[:30]:30} | {opp.market:8} {opp.outcome}{point_str} | "
                  f"PIN {int(opp.sharp_price):+4} vs {opp.soft_book} {int(opp.soft_price):+4} | "
                  f"Edge: {opp.edge_pct:.1f}%")
    
    return {
        "samples": samples_checked,
        "api_calls": api_calls,
        "opportunities": len(all_opportunities),
        "data": all_opportunities,
    }


def main():
    parser = argparse.ArgumentParser(description="Historical odds backtester")
    parser.add_argument("--sport", default="basketball_nba", help="Sport key (e.g., basketball_nba)")
    parser.add_argument("--days", type=int, default=7, help="Days to look back")
    parser.add_argument("--min-edge", type=float, default=3.0, help="Minimum edge percentage")
    parser.add_argument("--interval", type=int, default=12, help="Hours between samples")
    parser.add_argument("--test", action="store_true", help="Run a quick API test")
    args = parser.parse_args()
    
    if args.test:
        # Quick API test
        print("🧪 Testing Historical Odds API...")
        test_date = (datetime.utcnow() - timedelta(days=7)).strftime("%Y-%m-%dT12:00:00Z")
        print(f"Fetching {args.sport} odds from {test_date}")
        
        data = fetch_historical_odds(args.sport, test_date)
        if data:
            print(f"✓ Success! Got snapshot from {data.get('timestamp', 'unknown')}")
            print(f"  Previous: {data.get('previous_timestamp', 'N/A')}")
            print(f"  Next: {data.get('next_timestamp', 'N/A')}")
            events = data.get("data", [])
            print(f"  Events: {len(events)}")
            if events:
                sample = events[0]
                print(f"  Sample: {sample.get('away_team')} @ {sample.get('home_team')}")
                books = [b.get('key') for b in sample.get('bookmakers', [])]
                print(f"  Books: {', '.join(books[:5])}...")
        else:
            print("✗ Failed to fetch data")
        return
    
    # Run backtest
    end_date = datetime.utcnow() - timedelta(hours=1)  # Don't fetch too recent
    start_date = end_date - timedelta(days=args.days)
    
    results = run_backtest(
        sport=args.sport,
        start_date=start_date,
        end_date=end_date,
        min_edge=args.min_edge,
        sample_interval_hours=args.interval,
    )
    
    print(f"\n✅ Backtest complete!")


if __name__ == "__main__":
    main()

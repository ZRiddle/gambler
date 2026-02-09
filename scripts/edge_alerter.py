#!/usr/bin/env python3
"""
Edge Alerter - Monitor for +EV opportunities and send alerts.

Checks POD shadow bets and Odds API for opportunities on target books,
then sends alerts via webhook (Discord/Slack) or prints to console.

Usage:
    poetry run python scripts/edge_alerter.py --min-edge 3.0 --books draftkings,fanduel
"""

import argparse
import os
import sys
import json
import sqlite3
import requests
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Optional
from dataclasses import dataclass

# Config
DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'bet.db')
ODDS_API_KEY = os.environ.get("ODDS_API_KEY", "")
DISCORD_WEBHOOK = os.environ.get("DISCORD_BETTING_WEBHOOK", "")

# Target legal books
LEGAL_BOOKS = ["draftkings", "fanduel", "betmgm", "caesars", "pointsbet", "betrivers", "espnbet", "fanatics"]

# Sports to monitor
MAINSTREAM_SPORTS = [
    "basketball_nba",
    "basketball_ncaab", 
    "americanfootball_nfl",
    "icehockey_nhl",
    "baseball_mlb",
]


@dataclass
class Alert:
    sport: str
    matchup: str
    market: str
    outcome: str
    point: Optional[float]
    book: str
    price: int
    pinnacle_price: int
    edge_pct: float
    commence_time: str
    
    def to_message(self) -> str:
        point_str = f" {self.point:+.1f}" if self.point else ""
        return (
            f"🎯 **{self.edge_pct:.1f}% EDGE**\n"
            f"📍 {self.sport.upper()}: {self.matchup}\n"
            f"🎲 {self.market}: {self.outcome}{point_str}\n"
            f"💰 **{self.book}**: {self.price:+d} (PIN: {self.pinnacle_price:+d})\n"
            f"⏰ {self.commence_time}"
        )


def american_to_decimal(american: int) -> float:
    if american > 0:
        return (american / 100) + 1
    else:
        return (100 / abs(american)) + 1


def calculate_edge(sharp_price: int, soft_price: int) -> float:
    sharp_decimal = american_to_decimal(sharp_price)
    soft_decimal = american_to_decimal(soft_price)
    sharp_prob = 1 / sharp_decimal
    ev = (soft_decimal * sharp_prob) - 1
    return ev * 100


def fetch_live_odds(sport: str) -> Dict:
    """Fetch current odds from The Odds API."""
    url = f"https://api.the-odds-api.com/v4/sports/{sport}/odds"
    params = {
        "apiKey": ODDS_API_KEY,
        "regions": "us,us2,eu",
        "markets": "h2h,spreads,totals",
        "oddsFormat": "american",
    }
    resp = requests.get(url, params=params)
    if resp.status_code != 200:
        return {}
    return resp.json()


def find_alerts(data: List[Dict], min_edge: float, target_books: List[str]) -> List[Alert]:
    """Find +EV opportunities on target books vs Pinnacle."""
    alerts = []
    
    for event in data:
        home = event.get("home_team", "")
        away = event.get("away_team", "")
        matchup = f"{away} @ {home}"
        commence = event.get("commence_time", "")
        sport = event.get("sport_key", "")
        
        # Parse commence time
        try:
            dt = datetime.fromisoformat(commence.replace("Z", "+00:00"))
            commence_str = dt.astimezone().strftime("%m/%d %I:%M %p")
        except:
            commence_str = commence
        
        # Group by market+outcome+point
        grouped = {}
        for bm in event.get("bookmakers", []):
            book = bm.get("key", "")
            for market in bm.get("markets", []):
                mkey = market.get("key", "")
                for outcome in market.get("outcomes", []):
                    key = (mkey, outcome.get("name"), outcome.get("point"))
                    if key not in grouped:
                        grouped[key] = {"pinnacle": None, "targets": []}
                    
                    if book == "pinnacle":
                        grouped[key]["pinnacle"] = outcome.get("price")
                    elif book in target_books:
                        grouped[key]["targets"].append({
                            "book": book,
                            "price": outcome.get("price"),
                        })
        
        # Find edges
        for (mkey, oname, point), odds in grouped.items():
            pin = odds["pinnacle"]
            if not pin:
                continue
            
            for target in odds["targets"]:
                edge = calculate_edge(int(pin), int(target["price"]))
                if edge >= min_edge:
                    alerts.append(Alert(
                        sport=sport,
                        matchup=matchup,
                        market=mkey,
                        outcome=oname,
                        point=point,
                        book=target["book"],
                        price=int(target["price"]),
                        pinnacle_price=int(pin),
                        edge_pct=edge,
                        commence_time=commence_str,
                    ))
    
    return alerts


def send_discord_alert(alert: Alert):
    """Send alert to Discord webhook."""
    if not DISCORD_WEBHOOK:
        return False
    
    payload = {
        "content": alert.to_message(),
        "username": "Edge Alerter 🎯",
    }
    try:
        resp = requests.post(DISCORD_WEBHOOK, json=payload)
        return resp.status_code == 204
    except:
        return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--min-edge", type=float, default=3.0, help="Minimum edge percentage")
    parser.add_argument("--books", default="draftkings,fanduel,betmgm", help="Target books (comma-separated)")
    parser.add_argument("--sports", default=None, help="Sports to check (comma-separated, default: major US)")
    parser.add_argument("--discord", action="store_true", help="Send to Discord webhook")
    parser.add_argument("--continuous", action="store_true", help="Run continuously every 5 min")
    args = parser.parse_args()
    
    if not ODDS_API_KEY:
        print("ERROR: ODDS_API_KEY not set")
        return
    
    target_books = [b.strip().lower() for b in args.books.split(",")]
    sports = args.sports.split(",") if args.sports else MAINSTREAM_SPORTS
    
    print(f"🎯 Edge Alerter")
    print(f"   Min Edge: {args.min_edge}%")
    print(f"   Books: {', '.join(target_books)}")
    print(f"   Sports: {', '.join(sports)}")
    print()
    
    all_alerts = []
    
    for sport in sports:
        print(f"📡 Checking {sport}...", end=" ", flush=True)
        data = fetch_live_odds(sport)
        
        if not data:
            print("✗ No data")
            continue
        
        alerts = find_alerts(data, args.min_edge, target_books)
        all_alerts.extend(alerts)
        print(f"✓ {len(data)} events, {len(alerts)} alerts")
    
    print(f"\n{'='*60}")
    print(f"📊 Found {len(all_alerts)} opportunities")
    print(f"{'='*60}\n")
    
    if not all_alerts:
        print("No +EV opportunities right now. Check back later!")
        return
    
    # Sort by edge
    all_alerts.sort(key=lambda x: -x.edge_pct)
    
    for alert in all_alerts[:20]:  # Top 20
        print(alert.to_message())
        print()
        
        if args.discord:
            if send_discord_alert(alert):
                print("   → Sent to Discord ✓")
            else:
                print("   → Discord send failed")


if __name__ == "__main__":
    main()

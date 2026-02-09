#!/usr/bin/env python3
"""
Full Backtest with P&L - Pull historical odds, find opportunities, grade with actual scores.

Usage:
    poetry run python scripts/backtest_with_results.py --sport basketball_nba --days 7
"""

import argparse
import os
import requests
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional
from dataclasses import dataclass, field
import json

API_KEY = os.environ.get("ODDS_API_KEY", "")
BASE_URL = "https://api.the-odds-api.com/v4"

# Books
SHARP_BOOKS = ["pinnacle"]
SOFT_BOOKS = ["betonlineag", "bovada", "betmgm", "draftkings", "fanduel", "mybookieag", "betus", "everygame"]

# Bet sizing
UNIT_SIZE = 10.0  # $10 per bet


@dataclass
class Opportunity:
    timestamp: str
    event_id: str
    home_team: str
    away_team: str
    commence_time: str
    market: str
    outcome: str
    point: Optional[float]
    sharp_price: int
    soft_book: str
    soft_price: int
    edge_pct: float
    # Results (filled later)
    result: Optional[str] = None  # W, L, P (push)
    profit: float = 0.0
    home_score: Optional[int] = None
    away_score: Optional[int] = None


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


def calculate_profit(american_odds: int, stake: float, won: bool) -> float:
    """Calculate profit from a bet."""
    if not won:
        return -stake
    if american_odds > 0:
        return stake * (american_odds / 100)
    else:
        return stake * (100 / abs(american_odds))


def fetch_historical_odds(sport: str, date: str) -> Dict:
    url = f"{BASE_URL}/historical/sports/{sport}/odds"
    params = {
        "apiKey": API_KEY,
        "regions": "us,us2,eu",
        "markets": "h2h,spreads,totals",
        "oddsFormat": "american",
        "date": date,
    }
    resp = requests.get(url, params=params)
    if resp.status_code != 200:
        return {}
    return resp.json()


def fetch_scores(sport: str, days_from: int = 3) -> List[Dict]:
    url = f"{BASE_URL}/sports/{sport}/scores"
    params = {
        "apiKey": API_KEY,
        "daysFrom": days_from,
    }
    resp = requests.get(url, params=params)
    if resp.status_code != 200:
        return []
    return resp.json()


def find_opportunities(data: Dict, min_edge: float = 2.0, max_edge: float = 30.0) -> List[Opportunity]:
    """Find betting opportunities from odds snapshot."""
    opportunities = []
    
    if not data or "data" not in data:
        return opportunities
    
    timestamp = data.get("timestamp", "")
    
    for event in data.get("data", []):
        event_id = event.get("id", "")
        home_team = event.get("home_team", "")
        away_team = event.get("away_team", "")
        commence_time = event.get("commence_time", "")
        
        # Group odds by market+outcome+point
        grouped = {}
        for bookmaker in event.get("bookmakers", []):
            book_key = bookmaker.get("key", "")
            
            for market in bookmaker.get("markets", []):
                market_key = market.get("key", "")
                
                for outcome in market.get("outcomes", []):
                    key = (market_key, outcome.get("name", ""), outcome.get("point"))
                    
                    if key not in grouped:
                        grouped[key] = {"sharp": None, "soft": []}
                    
                    entry = {
                        "book": book_key,
                        "price": outcome.get("price", 0),
                    }
                    
                    if book_key in SHARP_BOOKS:
                        grouped[key]["sharp"] = entry
                    elif book_key in SOFT_BOOKS:
                        grouped[key]["soft"].append(entry)
        
        # Find opportunities
        for (market_key, outcome_name, point), odds_data in grouped.items():
            sharp = odds_data["sharp"]
            if not sharp:
                continue
            
            for soft in odds_data["soft"]:
                edge = calculate_edge(int(sharp["price"]), int(soft["price"]))
                
                if min_edge <= edge <= max_edge:
                    opportunities.append(Opportunity(
                        timestamp=timestamp,
                        event_id=event_id,
                        home_team=home_team,
                        away_team=away_team,
                        commence_time=commence_time,
                        market=market_key,
                        outcome=outcome_name,
                        point=point,
                        sharp_price=int(sharp["price"]),
                        soft_book=soft["book"],
                        soft_price=int(soft["price"]),
                        edge_pct=edge,
                    ))
    
    return opportunities


def grade_opportunity(opp: Opportunity, scores: Dict[str, Dict]) -> Opportunity:
    """Grade an opportunity based on actual game result."""
    
    # Find the game score
    game_score = scores.get(opp.event_id)
    if not game_score:
        return opp
    
    if not game_score.get("completed"):
        return opp
    
    home_score = game_score.get("home_score")
    away_score = game_score.get("away_score")
    
    if home_score is None or away_score is None:
        return opp
    
    opp.home_score = home_score
    opp.away_score = away_score
    
    # Determine winner
    if opp.market == "h2h":
        # Moneyline bet
        if home_score > away_score:
            winner = opp.home_team
        elif away_score > home_score:
            winner = opp.away_team
        else:
            opp.result = "P"  # Push on tie
            opp.profit = 0.0
            return opp
        
        if opp.outcome == winner:
            opp.result = "W"
            opp.profit = calculate_profit(opp.soft_price, UNIT_SIZE, True)
        else:
            opp.result = "L"
            opp.profit = -UNIT_SIZE
    
    elif opp.market == "totals":
        total = home_score + away_score
        line = opp.point or 0
        
        if opp.outcome == "Over":
            if total > line:
                opp.result = "W"
                opp.profit = calculate_profit(opp.soft_price, UNIT_SIZE, True)
            elif total < line:
                opp.result = "L"
                opp.profit = -UNIT_SIZE
            else:
                opp.result = "P"
                opp.profit = 0.0
        else:  # Under
            if total < line:
                opp.result = "W"
                opp.profit = calculate_profit(opp.soft_price, UNIT_SIZE, True)
            elif total > line:
                opp.result = "L"
                opp.profit = -UNIT_SIZE
            else:
                opp.result = "P"
                opp.profit = 0.0
    
    elif opp.market == "spreads":
        # Point spread
        line = opp.point or 0
        
        # Figure out which team we bet on
        if opp.outcome == opp.home_team:
            adjusted_score = home_score + line
            opponent_score = away_score
        else:
            adjusted_score = away_score + line
            opponent_score = home_score
        
        if adjusted_score > opponent_score:
            opp.result = "W"
            opp.profit = calculate_profit(opp.soft_price, UNIT_SIZE, True)
        elif adjusted_score < opponent_score:
            opp.result = "L"
            opp.profit = -UNIT_SIZE
        else:
            opp.result = "P"
            opp.profit = 0.0
    
    return opp


def run_backtest(sport: str, days: int, min_edge: float = 2.0):
    """Run full backtest with P&L."""
    
    print(f"\n{'='*70}")
    print(f"📊 FULL BACKTEST WITH P&L: {sport.upper()}")
    print(f"{'='*70}")
    print(f"Period: Last {days} days")
    print(f"Min Edge: {min_edge}%")
    print(f"Unit Size: ${UNIT_SIZE}")
    print()
    
    # Step 1: Fetch scores for grading
    print("📥 Fetching recent scores...")
    scores_data = fetch_scores(sport, days_from=days)
    
    # Build scores lookup
    scores = {}
    for game in scores_data:
        if game.get("completed"):
            game_scores = game.get("scores", [])
            home_score = next((int(s["score"]) for s in game_scores if s["name"] == game["home_team"]), None)
            away_score = next((int(s["score"]) for s in game_scores if s["name"] == game["away_team"]), None)
            scores[game["id"]] = {
                "completed": True,
                "home_team": game["home_team"],
                "away_team": game["away_team"],
                "home_score": home_score,
                "away_score": away_score,
            }
    
    print(f"   Found {len(scores)} completed games")
    
    # Step 2: Fetch historical odds and find opportunities
    print("\n📥 Fetching historical odds...")
    all_opportunities = []
    
    end_date = datetime.now(timezone.utc) - timedelta(hours=6)  # Games should be done
    
    # Sample at game start times (approximate)
    sample_times = ["18:00:00Z", "20:00:00Z", "22:00:00Z", "00:00:00Z", "02:00:00Z"]
    
    api_calls = 0
    for day_offset in range(days, 0, -1):
        date = end_date - timedelta(days=day_offset)
        date_str = date.strftime("%Y-%m-%d")
        
        for time_str in sample_times:
            if api_calls >= 15:
                print(f"\n   ⚠️ Pausing at {api_calls} API calls")
                break
            
            full_date = f"{date_str}T{time_str}"
            print(f"   {full_date}...", end=" ", flush=True)
            
            data = fetch_historical_odds(sport, full_date)
            api_calls += 1
            
            if data and "data" in data:
                opps = find_opportunities(data, min_edge)
                # Only keep opportunities for games that have scores
                opps = [o for o in opps if o.event_id in scores]
                all_opportunities.extend(opps)
                print(f"✓ {len(opps)} opps")
            else:
                print("✗")
        
        if api_calls >= 15:
            break
    
    print(f"\n   Total opportunities: {len(all_opportunities)}")
    
    # Step 3: Grade opportunities
    print("\n📊 Grading bets...")
    for opp in all_opportunities:
        grade_opportunity(opp, scores)
    
    graded = [o for o in all_opportunities if o.result]
    print(f"   Graded: {len(graded)} / {len(all_opportunities)}")
    
    # Step 4: Calculate results
    wins = [o for o in graded if o.result == "W"]
    losses = [o for o in graded if o.result == "L"]
    pushes = [o for o in graded if o.result == "P"]
    
    total_profit = sum(o.profit for o in graded)
    total_wagered = len([o for o in graded if o.result in ("W", "L")]) * UNIT_SIZE
    roi = (total_profit / total_wagered * 100) if total_wagered > 0 else 0
    
    print(f"\n{'='*70}")
    print("📈 BACKTEST RESULTS")
    print(f"{'='*70}")
    print(f"Record: {len(wins)}-{len(losses)}-{len(pushes)} (W-L-P)")
    print(f"Win Rate: {len(wins)/(len(wins)+len(losses))*100:.1f}%" if (len(wins)+len(losses)) > 0 else "N/A")
    print(f"Total Wagered: ${total_wagered:.2f}")
    print(f"Total Profit: ${total_profit:+.2f}")
    print(f"ROI: {roi:+.2f}%")
    
    # By book
    print(f"\n📊 Results by Book:")
    books = {}
    for opp in graded:
        if opp.soft_book not in books:
            books[opp.soft_book] = {"W": 0, "L": 0, "P": 0, "profit": 0.0, "edges": []}
        books[opp.soft_book][opp.result] += 1
        books[opp.soft_book]["profit"] += opp.profit
        books[opp.soft_book]["edges"].append(opp.edge_pct)
    
    for book, stats in sorted(books.items(), key=lambda x: -x[1]["profit"]):
        total = stats["W"] + stats["L"]
        wr = stats["W"] / total * 100 if total > 0 else 0
        avg_edge = sum(stats["edges"]) / len(stats["edges"]) if stats["edges"] else 0
        print(f"  {book:15} {stats['W']}-{stats['L']}-{stats['P']} | "
              f"WR: {wr:5.1f}% | Edge: {avg_edge:4.1f}% | P&L: ${stats['profit']:+7.2f}")
    
    # By market
    print(f"\n📊 Results by Market:")
    markets = {}
    for opp in graded:
        if opp.market not in markets:
            markets[opp.market] = {"W": 0, "L": 0, "P": 0, "profit": 0.0}
        markets[opp.market][opp.result] += 1
        markets[opp.market]["profit"] += opp.profit
    
    for market, stats in sorted(markets.items(), key=lambda x: -x[1]["profit"]):
        total = stats["W"] + stats["L"]
        wr = stats["W"] / total * 100 if total > 0 else 0
        print(f"  {market:15} {stats['W']}-{stats['L']}-{stats['P']} | WR: {wr:5.1f}% | P&L: ${stats['profit']:+7.2f}")
    
    # Show some example bets
    print(f"\n📝 Sample Graded Bets:")
    for opp in graded[:10]:
        point_str = f" {opp.point:+.1f}" if opp.point else ""
        score_str = f" ({opp.away_score}-{opp.home_score})" if opp.home_score else ""
        print(f"  [{opp.result}] {opp.away_team[:15]} @ {opp.home_team[:15]}{score_str} | "
              f"{opp.market} {opp.outcome}{point_str} @ {opp.soft_book} {opp.soft_price:+d} | "
              f"Edge: {opp.edge_pct:.1f}% | P&L: ${opp.profit:+.2f}")
    
    return {
        "wins": len(wins),
        "losses": len(losses),
        "pushes": len(pushes),
        "profit": total_profit,
        "roi": roi,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sport", default="basketball_nba")
    parser.add_argument("--days", type=int, default=3)
    parser.add_argument("--min-edge", type=float, default=2.0)
    args = parser.parse_args()
    
    if not API_KEY:
        print("ERROR: ODDS_API_KEY not set")
        return
    
    run_backtest(args.sport, args.days, args.min_edge)


if __name__ == "__main__":
    main()

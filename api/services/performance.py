from collections import defaultdict
from datetime import datetime
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from api.models.bet import Bet
from api.models.book import Book
from api.models.event import Event
from api.models.sport import Sport
from api.models.line import Line


def _base_query(
    db: Session,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    sport: Optional[str] = None,
    book: Optional[str] = None,
):
    query = (
        db.query(Bet)
        .join(Event, Bet.event_id == Event.id, isouter=True)
        .join(Sport, Event.sport_id == Sport.id, isouter=True)
        .join(Book, Bet.book_id == Book.id, isouter=True)
        .filter(Bet.status == "SUCCESS", Bet.is_winner.isnot(None))
    )
    if date_from:
        query = query.filter(Bet.created_at >= date_from)
    if date_to:
        query = query.filter(Bet.created_at <= date_to)
    if sport:
        query = query.filter(Sport.name == sport)
    if book:
        query = query.filter(Book.name == book)
    return query


def get_summary(
    db: Session,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    sport: Optional[str] = None,
    book: Optional[str] = None,
) -> dict:
    bets = _base_query(db, date_from, date_to, sport, book).order_by(Bet.created_at.asc()).all()

    if not bets:
        return {
            "total_profit": 0, "total_wagered": 0, "roi_pct": 0,
            "win_rate_pct": 0, "total_bets": 0, "wins": 0, "losses": 0,
            "current_streak": 0,
            "best_day": {"date": "", "profit": 0},
            "worst_day": {"date": "", "profit": 0},
            "avg_odds": 0, "avg_bet_size": 0,
        }

    wins = sum(1 for b in bets if b.is_winner)
    losses = len(bets) - wins
    total_wagered = sum(b.bet_amount or 0 for b in bets)
    total_profit = sum(
        (b.win_amount or 0) if b.is_winner else -(b.bet_amount or 0)
        for b in bets
    )
    roi_pct = (total_profit / total_wagered * 100) if total_wagered else 0

    # Current streak
    streak = 0
    for b in reversed(bets):
        if streak == 0:
            streak = 1 if b.is_winner else -1
        elif b.is_winner and streak > 0:
            streak += 1
        elif not b.is_winner and streak < 0:
            streak -= 1
        else:
            break

    # Daily aggregation for best/worst day
    daily: dict[str, float] = defaultdict(float)
    for b in bets:
        day = b.created_at.strftime("%Y-%m-%d") if b.created_at else "unknown"
        profit = (b.win_amount or 0) if b.is_winner else -(b.bet_amount or 0)
        daily[day] += profit

    best_day = max(daily.items(), key=lambda x: x[1]) if daily else ("", 0)
    worst_day = min(daily.items(), key=lambda x: x[1]) if daily else ("", 0)

    avg_odds = sum(b.odds or 0 for b in bets) / len(bets)
    avg_bet_size = total_wagered / len(bets)

    return {
        "total_profit": round(total_profit, 2),
        "total_wagered": round(total_wagered, 2),
        "roi_pct": round(roi_pct, 2),
        "win_rate_pct": round(wins / len(bets) * 100, 2),
        "total_bets": len(bets),
        "wins": wins,
        "losses": losses,
        "current_streak": streak,
        "best_day": {"date": best_day[0], "profit": round(best_day[1], 2)},
        "worst_day": {"date": worst_day[0], "profit": round(worst_day[1], 2)},
        "avg_odds": round(avg_odds, 1),
        "avg_bet_size": round(avg_bet_size, 2),
    }


def get_profit_curve(
    db: Session,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    sport: Optional[str] = None,
    book: Optional[str] = None,
) -> list[dict]:
    bets = _base_query(db, date_from, date_to, sport, book).order_by(Bet.created_at.asc()).all()

    daily: dict[str, dict] = {}
    for b in bets:
        day = b.created_at.strftime("%Y-%m-%d") if b.created_at else "unknown"
        if day not in daily:
            daily[day] = {"profit": 0.0, "wagered": 0.0, "count": 0}
        profit = (b.win_amount or 0) if b.is_winner else -(b.bet_amount or 0)
        daily[day]["profit"] += profit
        daily[day]["wagered"] += b.bet_amount or 0
        daily[day]["count"] += 1

    cumulative = 0.0
    curve = []
    for date in sorted(daily.keys()):
        d = daily[date]
        cumulative += d["profit"]
        daily_roi = (d["profit"] / d["wagered"] * 100) if d["wagered"] else 0
        curve.append({
            "date": date,
            "cumulative_profit": round(cumulative, 2),
            "daily_profit": round(d["profit"], 2),
            "daily_roi": round(daily_roi, 2),
            "bet_count": d["count"],
        })
    return curve

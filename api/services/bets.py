from datetime import datetime
from typing import Optional

from sqlalchemy import func, and_
from sqlalchemy.orm import Session

from api.models.bet import Bet
from api.models.book import Book
from api.models.event import Event
from api.models.line import Line
from api.models.sport import Sport
from api.models.pod_alert import PodAlert


def get_active_bets(db: Session) -> list[dict]:
    rows = (
        db.query(Bet)
        .filter(
            Bet.status == "SUCCESS",
            Bet.is_winner.is_(None),
            Bet.bet_id.isnot(None),
        )
        .order_by(Bet.created_at.desc())
        .all()
    )
    results = []
    for b in rows:
        event = b.event
        line = b.line
        book = b.book
        alert = b.alert
        results.append({
            "id": b.id,
            "book_name": book.name if book else "Unknown",
            "book_id": b.book_id,
            "event_name": event.name if event else "Unknown",
            "league": event.league if event else "",
            "sport": event.sport.name if event and event.sport else "",
            "market": line.market if line else "",
            "period": line.period if line else "",
            "line_name": line.name if line else "",
            "odds": b.odds,
            "bet_amount": b.bet_amount or 0,
            "to_win": b.to_win or 0,
            "status": str(b.status),
            "created_at": b.created_at,
            "event_start": event.start_date if event else None,
            "edge_pct": alert.perc_change if alert else None,
        })
    return results


def get_bet_history(
    db: Session,
    limit: int = 50,
    offset: int = 0,
    sport: Optional[str] = None,
    book: Optional[str] = None,
    market: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    is_winner: Optional[bool] = None,
) -> dict:
    query = (
        db.query(Bet)
        .join(Event, Bet.event_id == Event.id, isouter=True)
        .join(Line, Bet.line_id == Line.id, isouter=True)
        .join(Book, Bet.book_id == Book.id, isouter=True)
        .join(Sport, Event.sport_id == Sport.id, isouter=True)
        .filter(Bet.status == "SUCCESS", Bet.is_winner.isnot(None))
    )

    if sport:
        query = query.filter(Sport.name == sport)
    if book:
        query = query.filter(Book.name == book)
    if market:
        query = query.filter(Line.market == market)
    if date_from:
        query = query.filter(Bet.created_at >= date_from)
    if date_to:
        query = query.filter(Bet.created_at <= date_to)
    if is_winner is not None:
        query = query.filter(Bet.is_winner == is_winner)

    total = query.count()
    rows = query.order_by(Bet.created_at.desc()).offset(offset).limit(limit).all()

    items = []
    for b in rows:
        event = b.event
        line = b.line
        book_obj = b.book
        profit = (b.win_amount or 0) if b.is_winner else -(b.bet_amount or 0)
        items.append({
            "id": b.id,
            "book_name": book_obj.name if book_obj else "Unknown",
            "book_id": b.book_id,
            "event_name": event.name if event else "Unknown",
            "league": event.league if event else "",
            "sport": event.sport.name if event and event.sport else "",
            "market": line.market if line else "",
            "period": line.period if line else "",
            "line_name": line.name if line else "",
            "odds": b.odds,
            "bet_amount": b.bet_amount or 0,
            "to_win": b.to_win or 0,
            "win_amount": b.win_amount or 0,
            "is_winner": b.is_winner,
            "graded_status": b.graded_status,
            "profit": profit,
            "created_at": b.created_at,
            "closing_odds": b.closing_odds,
            "clv_captured": bool(b.clv_captured),
        })

    return {"items": items, "total": total, "limit": limit, "offset": offset}

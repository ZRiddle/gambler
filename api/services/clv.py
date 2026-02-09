from collections import defaultdict
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from api.models.bet import Bet
from api.models.book import Book
from api.models.event import Event
from api.models.line import Line
from api.models.sport import Sport


def _american_to_implied(odds: float) -> float:
    """Convert American odds to implied probability."""
    if odds >= 100:
        return 100 / (odds + 100)
    elif odds <= -100:
        return -odds / (-odds + 100)
    return 0.5


def get_clv_analysis(
    db: Session,
    sport: Optional[str] = None,
    book: Optional[str] = None,
    market: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
) -> dict:
    query = (
        db.query(Bet)
        .join(Event, Bet.event_id == Event.id, isouter=True)
        .join(Sport, Event.sport_id == Sport.id, isouter=True)
        .join(Book, Bet.book_id == Book.id, isouter=True)
        .join(Line, Bet.line_id == Line.id, isouter=True)
        .filter(
            Bet.status == "SUCCESS",
            Bet.is_winner.isnot(None),
            Bet.closing_odds.isnot(None),
        )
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

    bets = query.all()

    if not bets:
        return {
            "avg_clv_pct": 0, "clv_capture_rate": 0,
            "total_bets_with_closing": 0,
            "by_sport": [], "by_book": [], "by_market": [],
            "time_series": [],
        }

    # Calculate CLV for each bet
    clv_data = []
    for b in bets:
        open_prob = _american_to_implied(b.odds)
        close_prob = _american_to_implied(b.closing_odds)
        if open_prob > 0 and close_prob > 0:
            clv_pct = (close_prob - open_prob) / open_prob * 100
            captured = clv_pct > 0
            clv_data.append({
                "bet": b,
                "clv_pct": clv_pct,
                "captured": captured,
            })

    total_with_closing = len(clv_data)
    captured_count = sum(1 for d in clv_data if d["captured"])
    avg_clv = sum(d["clv_pct"] for d in clv_data) / total_with_closing if total_with_closing else 0

    def _segment_stats(items):
        if not items:
            return {"avg_clv": 0, "capture_rate": 0, "count": 0}
        avg = sum(d["clv_pct"] for d in items) / len(items)
        cap = sum(1 for d in items if d["captured"]) / len(items) * 100
        return {"avg_clv": round(avg, 2), "capture_rate": round(cap, 2), "count": len(items)}

    # By sport
    by_sport: dict[str, list] = defaultdict(list)
    for d in clv_data:
        event = d["bet"].event
        sport_name = event.sport.name if event and event.sport else "Unknown"
        by_sport[sport_name].append(d)

    # By book
    by_book: dict[str, list] = defaultdict(list)
    for d in clv_data:
        book_obj = d["bet"].book
        book_name = book_obj.name if book_obj else "Unknown"
        by_book[book_name].append(d)

    # By market
    by_market: dict[str, list] = defaultdict(list)
    for d in clv_data:
        line = d["bet"].line
        mkt = line.market if line else "Unknown"
        by_market[mkt].append(d)

    # Time series (daily)
    by_date: dict[str, list] = defaultdict(list)
    for d in clv_data:
        day = d["bet"].created_at.strftime("%Y-%m-%d") if d["bet"].created_at else "unknown"
        by_date[day].append(d)

    return {
        "avg_clv_pct": round(avg_clv, 2),
        "clv_capture_rate": round(captured_count / total_with_closing * 100, 2) if total_with_closing else 0,
        "total_bets_with_closing": total_with_closing,
        "by_sport": [
            {"name": k, **_segment_stats(v)} for k, v in sorted(by_sport.items())
        ],
        "by_book": [
            {"name": k, **_segment_stats(v)} for k, v in sorted(by_book.items())
        ],
        "by_market": [
            {"name": k, **_segment_stats(v)} for k, v in sorted(by_market.items())
        ],
        "time_series": [
            {"date": k, **_segment_stats(v)} for k, v in sorted(by_date.items())
        ],
    }

from sqlalchemy import func
from sqlalchemy.orm import Session

from api.models.bet import Bet
from api.models.book import Book


def get_book_status(db: Session) -> list[dict]:
    books = db.query(Book).all()
    results = []

    for book in books:
        bets = (
            db.query(Bet)
            .filter(
                Bet.book_id == book.id,
                Bet.status == "SUCCESS",
                Bet.is_winner.isnot(None),
            )
            .all()
        )

        bet_count = len(bets)
        win_count = sum(1 for b in bets if b.is_winner)
        loss_count = bet_count - win_count
        total_wagered = sum(b.bet_amount or 0 for b in bets)
        total_profit = sum(
            (b.win_amount or 0) if b.is_winner else -(b.bet_amount or 0)
            for b in bets
        )
        roi_pct = (total_profit / total_wagered * 100) if total_wagered else 0
        win_rate_pct = (win_count / bet_count * 100) if bet_count else 0

        # Estimate heat level from recent win rate
        recent_bets = sorted(bets, key=lambda b: b.created_at or "", reverse=True)[:50]
        if recent_bets:
            recent_wins = sum(1 for b in recent_bets if b.is_winner)
            recent_wr = recent_wins / len(recent_bets)
            # Heat rises with win rate above 53%
            heat = min(max(0, (recent_wr - 0.53) * 5), 1.0)
        else:
            heat = 0.0

        last_bet = (
            db.query(func.max(Bet.created_at))
            .filter(Bet.book_id == book.id, Bet.status == "SUCCESS")
            .scalar()
        )

        results.append({
            "id": book.id,
            "name": book.name,
            "bet_count": bet_count,
            "win_count": win_count,
            "loss_count": loss_count,
            "total_wagered": round(total_wagered, 2),
            "total_profit": round(total_profit, 2),
            "roi_pct": round(roi_pct, 2),
            "win_rate_pct": round(win_rate_pct, 2),
            "heat_level": round(heat, 3),
            "is_limited": heat > 0.7,
            "last_bet_at": last_bet,
        })

    return results

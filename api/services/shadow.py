from datetime import datetime
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from api.models.shadow_bet import ShadowBet


def _build_query(
    db: Session,
    strategies: Optional[list[str]] = None,
    sport: Optional[str] = None,
    market: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
):
    query = db.query(ShadowBet)
    if strategies:
        query = query.filter(ShadowBet.strategy_name.in_(strategies))
    if sport:
        query = query.filter(ShadowBet.sport == sport)
    if market:
        query = query.filter(ShadowBet.market == market)
    if date_from:
        query = query.filter(ShadowBet.created_at >= date_from)
    if date_to:
        query = query.filter(ShadowBet.created_at <= date_to)
    return query


def _compute_strategy_stats(bets: list) -> dict:
    total = len(bets)
    graded = [b for b in bets if b.is_graded]
    graded_count = len(graded)
    wins = sum(1 for b in graded if b.is_winner)
    losses = graded_count - wins
    wagered = sum(b.hypothetical_amount or 0 for b in graded)
    profit = sum(b.hypothetical_profit or 0 for b in graded)
    avg_edge = sum(b.edge_pct or 0 for b in bets) / total if total else 0

    return {
        "total_bets": total,
        "graded_count": graded_count,
        "wins": wins,
        "losses": losses,
        "win_rate_pct": round(wins / graded_count * 100, 2) if graded_count else 0,
        "roi_pct": round(profit / wagered * 100, 2) if wagered else 0,
        "total_wagered": round(wagered, 2),
        "total_profit": round(profit, 2),
        "avg_edge_pct": round(avg_edge, 2),
    }


def get_strategies(db: Session) -> list[dict]:
    all_bets = db.query(ShadowBet).all()

    by_strategy: dict[str, list] = {}
    for b in all_bets:
        by_strategy.setdefault(b.strategy_name, []).append(b)

    results = []
    for name, bets in sorted(by_strategy.items()):
        stats = _compute_strategy_stats(bets)
        stats["strategy_name"] = name
        results.append(stats)

    return results


def get_strategy_comparison(
    db: Session,
    strategies: Optional[list[str]] = None,
    sport: Optional[str] = None,
    market: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
) -> list[dict]:
    all_bets = _build_query(db, strategies, sport, market, date_from, date_to).all()

    by_strategy: dict[str, list] = {}
    for b in all_bets:
        by_strategy.setdefault(b.strategy_name, []).append(b)

    results = []
    for name, bets in sorted(by_strategy.items()):
        stats = _compute_strategy_stats(bets)
        stats["strategy_name"] = name
        results.append(stats)

    return results

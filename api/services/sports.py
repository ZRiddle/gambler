from collections import defaultdict

from sqlalchemy.orm import Session

from api.models.bet import Bet
from api.models.event import Event
from api.models.sport import Sport
from api.models.line import Line


def get_sport_breakdown(db: Session) -> list[dict]:
    bets = (
        db.query(Bet)
        .join(Event, Bet.event_id == Event.id, isouter=True)
        .join(Sport, Event.sport_id == Sport.id, isouter=True)
        .join(Line, Bet.line_id == Line.id, isouter=True)
        .filter(Bet.status == "SUCCESS", Bet.is_winner.isnot(None))
        .all()
    )

    # Group by sport, then league
    sports: dict[str, dict] = {}
    for b in bets:
        event = b.event
        sport_name = event.sport.name if event and event.sport else "Unknown"
        sport_id = event.sport_id if event else 0
        league = event.league if event else "Unknown"
        profit = (b.win_amount or 0) if b.is_winner else -(b.bet_amount or 0)

        key = sport_name
        if key not in sports:
            sports[key] = {
                "sport": sport_name,
                "sport_id": sport_id,
                "bets": [],
                "leagues": defaultdict(list),
            }
        sports[key]["bets"].append(b)
        sports[key]["leagues"][league].append(b)

    results = []
    for sport_data in sports.values():
        all_bets = sport_data["bets"]
        bet_count = len(all_bets)
        wins = sum(1 for b in all_bets if b.is_winner)
        wagered = sum(b.bet_amount or 0 for b in all_bets)
        profit = sum(
            (b.win_amount or 0) if b.is_winner else -(b.bet_amount or 0)
            for b in all_bets
        )

        league_list = []
        for league_name, league_bets in sport_data["leagues"].items():
            lcount = len(league_bets)
            lwins = sum(1 for b in league_bets if b.is_winner)
            lwagered = sum(b.bet_amount or 0 for b in league_bets)
            lprofit = sum(
                (b.win_amount or 0) if b.is_winner else -(b.bet_amount or 0)
                for b in league_bets
            )
            league_list.append({
                "league": league_name or "Unknown",
                "bet_count": lcount,
                "win_rate_pct": round(lwins / lcount * 100, 2) if lcount else 0,
                "roi_pct": round(lprofit / lwagered * 100, 2) if lwagered else 0,
                "total_profit": round(lprofit, 2),
                "avg_odds": round(sum(b.odds or 0 for b in league_bets) / lcount, 1) if lcount else 0,
            })

        league_list.sort(key=lambda x: x["total_profit"], reverse=True)

        results.append({
            "sport": sport_data["sport"],
            "sport_id": sport_data["sport_id"],
            "bet_count": bet_count,
            "win_rate_pct": round(wins / bet_count * 100, 2) if bet_count else 0,
            "roi_pct": round(profit / wagered * 100, 2) if wagered else 0,
            "total_profit": round(profit, 2),
            "avg_odds": round(sum(b.odds or 0 for b in all_bets) / bet_count, 1) if bet_count else 0,
            "leagues": league_list,
        })

    results.sort(key=lambda x: x["total_profit"], reverse=True)
    return results

"""Universal bet grading module.

Implements the grading specification from docs/SCORING_AND_BACKTEST_DESIGN.md.
Handles all market types, push detection, and sport-specific rules.
"""

import math
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class GradeResult:
    """Result of grading a bet."""
    result: str              # "W", "L", "P" (push), "VOID", "UNGRADED"
    profit: float = 0.0      # Positive for win, negative for loss, 0 for push/void
    reason: str = ""         # For VOID/UNGRADED: explanation
    home_score: Optional[int] = None
    away_score: Optional[int] = None
    period_scores: Optional[dict] = None  # {"1H": [55, 48], "Q1": [28, 22]}


# Sports where a tie in moneyline is a push (two-way ML)
TWO_WAY_ML_SPORTS = {"Basketball", "Baseball", "Football", "Hockey", "MMA", "Tennis", "Volleyball"}

# Sports where a tie is a valid outcome (three-way ML)
THREE_WAY_ML_SPORTS = {"Soccer"}

# Sports where OT is included in standard grading
OT_INCLUDED_SPORTS = {"Basketball", "Baseball", "Football", "MMA", "Tennis", "Volleyball"}

# Hockey: regulation-time ML is the default for Pinnacle, but varies by book
# We default to including OT/SO for grading (most sportsbook standard)
HOCKEY_OT_INCLUDED = True


def american_to_decimal(odds: int) -> float:
    """Convert American odds to decimal odds."""
    if odds > 0:
        return (odds / 100.0) + 1
    elif odds < 0:
        return (100.0 / abs(odds)) + 1
    else:
        return 2.0  # Even money


def calculate_profit(odds: int, stake: float, won: bool) -> float:
    """Calculate profit from a bet at given American odds."""
    if not won:
        return -stake
    if odds > 0:
        return stake * (odds / 100.0)
    elif odds < 0:
        return stake * (100.0 / abs(odds))
    else:
        return stake  # Even money


def grade_moneyline(
    outcome: str,
    home_team: str,
    away_team: str,
    home_score: float,
    away_score: float,
    sport: str,
    bet_odds: int,
    bet_amount: float,
    game_status: str = "completed",
) -> GradeResult:
    """Grade a moneyline bet.

    Args:
        outcome: The bet outcome -- team name or "Draw"
        home_team: Home team name
        away_team: Away team name
        home_score: Final score for home team
        away_score: Final score for away team
        sport: Sport name (e.g., "Basketball", "Soccer")
        bet_odds: American odds at placement
        bet_amount: Bet amount
        game_status: Game completion status
    """
    if game_status in ("cancelled", "postponed", "abandoned", "walkover"):
        return GradeResult(result="VOID", profit=0.0, reason=game_status,
                           home_score=int(home_score) if home_score is not None else None,
                           away_score=int(away_score) if away_score is not None else None)

    if home_score is None or away_score is None:
        return GradeResult(result="UNGRADED", reason="missing_scores")

    outcome_lower = outcome.lower().strip()
    home_lower = home_team.lower().strip()
    away_lower = away_team.lower().strip()

    is_draw_bet = "draw" in outcome_lower
    is_home_bet = (outcome_lower == home_lower
                   or home_lower in outcome_lower
                   or outcome_lower in home_lower)
    is_away_bet = (outcome_lower == away_lower
                   or away_lower in outcome_lower
                   or outcome_lower in away_lower)

    # Determine actual result
    if home_score > away_score:
        actual = "home"
    elif away_score > home_score:
        actual = "away"
    else:
        actual = "draw"

    # Soccer: three-way moneyline
    if sport in THREE_WAY_ML_SPORTS:
        if is_draw_bet:
            won = actual == "draw"
        elif is_home_bet:
            won = actual == "home"
        elif is_away_bet:
            won = actual == "away"
        else:
            return GradeResult(result="UNGRADED", reason="cannot_match_outcome",
                               home_score=int(home_score), away_score=int(away_score))

        profit = calculate_profit(bet_odds, bet_amount, won)
        return GradeResult(
            result="W" if won else "L",
            profit=profit,
            home_score=int(home_score),
            away_score=int(away_score),
        )

    # Two-way moneyline (US sports)
    if actual == "draw":
        # Tie = push in two-way ML
        return GradeResult(result="P", profit=0.0,
                           home_score=int(home_score), away_score=int(away_score))

    if is_home_bet:
        won = actual == "home"
    elif is_away_bet:
        won = actual == "away"
    else:
        return GradeResult(result="UNGRADED", reason="cannot_match_outcome",
                           home_score=int(home_score), away_score=int(away_score))

    profit = calculate_profit(bet_odds, bet_amount, won)
    return GradeResult(
        result="W" if won else "L",
        profit=profit,
        home_score=int(home_score),
        away_score=int(away_score),
    )


def grade_spread(
    outcome: str,
    points: float,
    home_team: str,
    away_team: str,
    home_score: float,
    away_score: float,
    bet_odds: int,
    bet_amount: float,
    game_status: str = "completed",
) -> GradeResult:
    """Grade a spread bet.

    Args:
        outcome: Team name the bet is on
        points: Spread line (negative = favorite, applied to bet team's score)
        home_team: Home team name
        away_team: Away team name
        home_score: Final score
        away_score: Final score
        bet_odds: American odds at placement
        bet_amount: Bet amount
        game_status: Game completion status
    """
    if game_status in ("cancelled", "postponed", "abandoned"):
        return GradeResult(result="VOID", profit=0.0, reason=game_status)

    if home_score is None or away_score is None:
        return GradeResult(result="UNGRADED", reason="missing_scores")

    outcome_lower = outcome.lower().strip()
    home_lower = home_team.lower().strip()
    away_lower = away_team.lower().strip()

    is_home_bet = (outcome_lower == home_lower
                   or home_lower in outcome_lower
                   or outcome_lower in home_lower)

    if is_home_bet:
        adjusted = home_score + points
        opponent = away_score
    else:
        adjusted = away_score + points
        opponent = home_score

    if adjusted > opponent:
        profit = calculate_profit(bet_odds, bet_amount, True)
        return GradeResult(result="W", profit=profit,
                           home_score=int(home_score), away_score=int(away_score))
    elif adjusted < opponent:
        return GradeResult(result="L", profit=-bet_amount,
                           home_score=int(home_score), away_score=int(away_score))
    else:
        # Push: adjusted == opponent (whole-number spread)
        return GradeResult(result="P", profit=0.0,
                           home_score=int(home_score), away_score=int(away_score))


def grade_total(
    outcome: str,
    points: float,
    home_score: float,
    away_score: float,
    bet_odds: int,
    bet_amount: float,
    game_status: str = "completed",
) -> GradeResult:
    """Grade an over/under total bet.

    Args:
        outcome: "Over" or "Under"
        points: Total line
        home_score: Final score
        away_score: Final score
        bet_odds: American odds at placement
        bet_amount: Bet amount
        game_status: Game completion status
    """
    if game_status in ("cancelled", "postponed", "abandoned"):
        return GradeResult(result="VOID", profit=0.0, reason=game_status)

    if home_score is None or away_score is None:
        return GradeResult(result="UNGRADED", reason="missing_scores")

    actual_total = home_score + away_score
    outcome_lower = outcome.lower().strip()

    if "over" in outcome_lower:
        if actual_total > points:
            profit = calculate_profit(bet_odds, bet_amount, True)
            return GradeResult(result="W", profit=profit,
                               home_score=int(home_score), away_score=int(away_score))
        elif actual_total < points:
            return GradeResult(result="L", profit=-bet_amount,
                               home_score=int(home_score), away_score=int(away_score))
        else:
            return GradeResult(result="P", profit=0.0,
                               home_score=int(home_score), away_score=int(away_score))
    elif "under" in outcome_lower:
        if actual_total < points:
            profit = calculate_profit(bet_odds, bet_amount, True)
            return GradeResult(result="W", profit=profit,
                               home_score=int(home_score), away_score=int(away_score))
        elif actual_total > points:
            return GradeResult(result="L", profit=-bet_amount,
                               home_score=int(home_score), away_score=int(away_score))
        else:
            return GradeResult(result="P", profit=0.0,
                               home_score=int(home_score), away_score=int(away_score))
    else:
        return GradeResult(result="UNGRADED", reason="unknown_total_side")


def _is_quarter_line(points: float) -> bool:
    """Check if a line is a quarter-line (e.g., +0.25, -1.75)."""
    frac = abs(points) % 0.5
    return abs(frac - 0.25) < 0.001


def grade_asian_handicap(
    outcome: str,
    points: float,
    home_team: str,
    away_team: str,
    home_score: float,
    away_score: float,
    bet_odds: int,
    bet_amount: float,
    game_status: str = "completed",
) -> GradeResult:
    """Grade an Asian handicap (quarter-line) spread bet.

    Quarter lines split the bet into two halves on the adjacent half-lines.
    E.g., +0.25 = half on +0 and half on +0.5.
    """
    if game_status in ("cancelled", "postponed", "abandoned"):
        return GradeResult(result="VOID", profit=0.0, reason=game_status)

    if home_score is None or away_score is None:
        return GradeResult(result="UNGRADED", reason="missing_scores")

    # Split into two half-lines
    lower = math.floor(points * 2) / 2.0
    upper = math.ceil(points * 2) / 2.0
    half_stake = bet_amount / 2.0

    r_lower = grade_spread(
        outcome, lower, home_team, away_team, home_score, away_score,
        bet_odds, half_stake, game_status,
    )
    r_upper = grade_spread(
        outcome, upper, home_team, away_team, home_score, away_score,
        bet_odds, half_stake, game_status,
    )

    total_profit = r_lower.profit + r_upper.profit

    # Determine combined result
    if r_lower.result == "W" and r_upper.result == "W":
        result = "W"
    elif r_lower.result == "L" and r_upper.result == "L":
        result = "L"
    elif r_lower.result == "P" and r_upper.result == "P":
        result = "P"
    else:
        # Mixed result: half win/half push, half loss/half push, or half win/half loss
        if total_profit > 0:
            result = "W"
        elif total_profit < 0:
            result = "L"
        else:
            result = "P"

    return GradeResult(
        result=result,
        profit=total_profit,
        home_score=int(home_score),
        away_score=int(away_score),
    )


def grade_team_total(
    outcome: str,
    points: float,
    team_name: str,
    home_team: str,
    away_team: str,
    home_score: float,
    away_score: float,
    bet_odds: int,
    bet_amount: float,
    game_status: str = "completed",
) -> GradeResult:
    """Grade a team total (over/under on a single team's score).

    Args:
        outcome: "Over" or "Under"
        points: Total line
        team_name: Which team's score to use (parsed from market string)
        home_team/away_team: Team names
        home_score/away_score: Final scores
        bet_odds: American odds
        bet_amount: Bet amount
        game_status: Game completion status
    """
    if game_status in ("cancelled", "postponed", "abandoned"):
        return GradeResult(result="VOID", profit=0.0, reason=game_status)

    if home_score is None or away_score is None:
        return GradeResult(result="UNGRADED", reason="missing_scores")

    team_lower = team_name.lower().strip()
    home_lower = home_team.lower().strip()
    away_lower = away_team.lower().strip()

    if team_lower in home_lower or home_lower in team_lower:
        team_score = home_score
    elif team_lower in away_lower or away_lower in team_lower:
        team_score = away_score
    else:
        return GradeResult(result="UNGRADED", reason="cannot_match_team_total_team",
                           home_score=int(home_score), away_score=int(away_score))

    outcome_lower = outcome.lower().strip()

    if "over" in outcome_lower:
        if team_score > points:
            profit = calculate_profit(bet_odds, bet_amount, True)
            return GradeResult(result="W", profit=profit,
                               home_score=int(home_score), away_score=int(away_score))
        elif team_score < points:
            return GradeResult(result="L", profit=-bet_amount,
                               home_score=int(home_score), away_score=int(away_score))
        else:
            return GradeResult(result="P", profit=0.0,
                               home_score=int(home_score), away_score=int(away_score))
    elif "under" in outcome_lower:
        if team_score < points:
            profit = calculate_profit(bet_odds, bet_amount, True)
            return GradeResult(result="W", profit=profit,
                               home_score=int(home_score), away_score=int(away_score))
        elif team_score > points:
            return GradeResult(result="L", profit=-bet_amount,
                               home_score=int(home_score), away_score=int(away_score))
        else:
            return GradeResult(result="P", profit=0.0,
                               home_score=int(home_score), away_score=int(away_score))
    else:
        return GradeResult(result="UNGRADED", reason="unknown_team_total_side")


def _parse_team_from_market(market: str) -> Optional[str]:
    """Extract team name from a team-total market string.

    E.g., 'Total - Los Angeles Lakers' -> 'Los Angeles Lakers'
    """
    for sep in [" - ", " – "]:
        if sep in market:
            return market.split(sep, 1)[1].strip()
    return None


def grade_bet(
    market: str,
    outcome: str,
    points: float,
    sport: str,
    period: str,
    home_team: str,
    away_team: str,
    home_score: float,
    away_score: float,
    bet_odds: int,
    bet_amount: float,
    game_status: str = "completed",
) -> GradeResult:
    """Universal grading function. Routes to market-specific logic.

    Args:
        market: Market type -- "MoneyLine", "Spread", "Total", "h2h", "spreads", "totals",
                "Set Spread", "Set Total", etc.
        outcome: Team name, "Over", "Under", "Draw"
        points: Spread/total line (0 for ML)
        sport: Sport name
        period: "Game", "Reg", "1H", "Q1", "P1", etc.
        home_team: Home team name
        away_team: Away team name
        home_score: Final (or period) score
        away_score: Final (or period) score
        bet_odds: American odds at placement
        bet_amount: Bet amount
        game_status: "completed", "cancelled", "postponed", etc.
    """
    if game_status in ("cancelled", "postponed", "abandoned", "walkover"):
        return GradeResult(result="VOID", profit=0.0, reason=game_status)

    # Only grade full-game / regulation periods for now
    # Period-specific grading requires period scores which we don't have yet
    if period.lower() not in ("game", "reg", "full_game", "0", "6", ""):
        return GradeResult(result="UNGRADED", reason=f"period_not_supported:{period}")

    market_lower = market.lower()

    # Moneyline / h2h
    if market_lower in ("moneyline", "h2h", "money_line"):
        return grade_moneyline(
            outcome, home_team, away_team, home_score, away_score,
            sport, bet_odds, bet_amount, game_status,
        )

    # Spread (including Asian handicap quarter lines)
    if "spread" in market_lower and "set" not in market_lower:
        if points is not None and _is_quarter_line(points):
            return grade_asian_handicap(
                outcome, points, home_team, away_team, home_score, away_score,
                bet_odds, bet_amount, game_status,
            )
        return grade_spread(
            outcome, points, home_team, away_team, home_score, away_score,
            bet_odds, bet_amount, game_status,
        )

    # Team Total (e.g., "Total - Los Angeles Lakers")
    team_name = _parse_team_from_market(market)
    if team_name and "total" in market_lower:
        return grade_team_total(
            outcome, points, team_name, home_team, away_team,
            home_score, away_score, bet_odds, bet_amount, game_status,
        )

    # Total (O/U) -- standard game total
    if market_lower in ("total", "totals") or (
        "total" in market_lower and "set" not in market_lower
    ):
        # Quarter-line totals use Asian handicap split logic
        if points is not None and _is_quarter_line(points):
            lower = math.floor(points * 2) / 2.0
            upper = math.ceil(points * 2) / 2.0
            half_stake = bet_amount / 2.0
            r_lower = grade_total(outcome, lower, home_score, away_score,
                                  bet_odds, half_stake, game_status)
            r_upper = grade_total(outcome, upper, home_score, away_score,
                                  bet_odds, half_stake, game_status)
            total_profit = r_lower.profit + r_upper.profit
            if r_lower.result == "W" and r_upper.result == "W":
                result = "W"
            elif r_lower.result == "L" and r_upper.result == "L":
                result = "L"
            elif total_profit > 0:
                result = "W"
            elif total_profit < 0:
                result = "L"
            else:
                result = "P"
            return GradeResult(result=result, profit=total_profit,
                               home_score=int(home_score) if home_score is not None else None,
                               away_score=int(away_score) if away_score is not None else None)
        return grade_total(
            outcome, points, home_score, away_score,
            bet_odds, bet_amount, game_status,
        )

    # Set Spread (Tennis, Volleyball) -- treat same as spread but with set counts
    if "set spread" in market_lower or "set_spread" in market_lower:
        return grade_spread(
            outcome, points, home_team, away_team, home_score, away_score,
            bet_odds, bet_amount, game_status,
        )

    # Set Total -- treat same as total but with set counts
    if "set total" in market_lower or "set_total" in market_lower:
        return grade_total(
            outcome, points, home_score, away_score,
            bet_odds, bet_amount, game_status,
        )

    # Prop/exotic markets that cannot be graded with score data
    ungraded_markets = (
        "corners", "bookings", "shots", "strikes", "takedowns",
        "goes the distance", "clean sheet", "penalty", "hattrick",
        "red card", "both teams", "double chance", "draw no bet",
        "total hits", "total bases", "total earned", "total strikeouts",
        "total pitcher", "total h+r+e",
    )
    for m in ungraded_markets:
        if m in market_lower:
            return GradeResult(result="UNGRADED", reason=f"exotic_market:{market}")

    return GradeResult(result="UNGRADED", reason=f"unknown_market:{market}")

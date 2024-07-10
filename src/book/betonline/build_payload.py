from src import const
from src.bet.utils import yellow
from src.db import Line
from src import global_config as conf

from src.book.betonline import logger

"""
Goes the distance

{
    "state": {
        "lines": [{
                      "eventId": 29411, 
                      "marketId": 661342121, 
                      "selectionId": 661342123, 
                      "periodId": 0, 
                      "wagerType": 2,
                      "overUnder": 0, 
                      "marketType": 2, 
                      "source": 3
                  }], "straight": {
            "picks": [{
                          "lineIndex": 0, 
                          "odds": -170, 
                          "points": 0, 
                          "initialOdds": -170, 
                          "initialPoints": 0,
                          "toRisk": 2, 
                          "pitcherOption": -1, 
                          "useFreePlay": False
                      }]
        }, "parlay": {"picks": []}, "robin": {"picks": [], "robinOptions": []}, "teaser": {"picks": []},
        "ifbet": {"picks": [], "ifBetOptionSelected": 0}, "reverse": {"picks": []}
    }, "isConfirmedBet": True, "lineChangeOption": 1, "device": 3
}
"""


def build_payload(line: Line, amount: float, use_free_play: bool = False) -> dict:
    """Build payload to place a bet."""
    pitcher_option = -1
    if line.event.league == "MLB":
        pitcher_option = 1
    value = 0
    if line.value is not None:
        value = float(line.value)
    over_under = 0
    if "Total" in line.market:
        over_under = 1 if line.name == "Over" else 2

    if "-" in str(line.outcome_id):
        market_id, outcome_id = line.outcome_id.split("-")
    else:
        market_id = 1
        outcome_id = line.outcome_id
    return {
        "state": {
            "lines": [{
                "eventId": line.game_id,
                "marketId": market_id,  # Always 1?
                "selectionId": outcome_id,
                "periodId": _get_period_id(line.period, line.event.sport_id),
                "wagerType": _get_wager_type(line.market),
                "overUnder": over_under,
                "marketType": 0,  # Always 0?
                "source": 3,  # Always 3 (Desktop)
            }],
            "straight": {
                "picks": [{
                    "lineIndex": 0,
                    "odds": line.last_odds,
                    "points": value,
                    "initialOdds": line.last_odds,
                    "initialPoints": value,
                    "toRisk": amount,
                    "pitcherOption": pitcher_option,
                    "useFreePlay": use_free_play,
                }]
            },
            "parlay": {"picks": [], "toRisk": 0}, "robin": {"picks": [], "robinOptions": []},
            "teaser": {"picks": []},
            "ifbet": {"picks": [], "ifBetOptionSelected": 0}, "reverse": {"picks": []}
        },
        "isConfirmedBet": True,
        "lineChangeOption": 0,
        "device": 3,
    }


def build_addline_payload(line: Line) -> dict:
    """Build payload to place a bet."""
    value = 0
    if line.value is not None:
        value = float(line.value)
    over_under = 0
    if "Total" in line.market:
        over_under = 1 if line.name == "Over" else 2

    if "-" in str(line.outcome_id):
        market_id, outcome_id = line.outcome_id.split("-")
    else:
        market_id = 1
        outcome_id = line.outcome_id
    return {
        "newPick": {
            "line": {
                "eventId": line.game_id,
                "marketId": market_id,  # Always 1?
                "selectionId": outcome_id,
                "periodId": _get_period_id(line.period, line.event.sport_id),
                "wagerType": _get_wager_type(line.market),
                "overUnder": over_under,
                "marketType": 0,  # Always 0?
                "source": 3,  # Always 3 (Desktop)
            },
            "odds": line.last_odds,
            "points": value,
        },
        "lines": [],
        "parlay": {"picks": []},
        "teaser": {"picks": []},
        "ifbet": {"picks": [], "ifBetOptionSelected": 0}, "reverse": {"picks": []}
    }


def _get_wager_type(market_name) -> int:
    """Get market id."""
    if market_name in [
        const.Market.SPREAD,
        const.Market.SET_SPREAD,
        const.Market.MOST_CORNERS,
    ]:
        return 1
    if market_name in [const.Market.MONEYLINE]:
        return 2
    if market_name in [
        const.Market.TOTAL,
        const.Market.TOTAL_HRE,
        const.Market.CORNERS_TOTAL,
        const.Market.BOOKINGS_TOTAL
    ]:
        return 3
    if "Total - " in market_name:
        # Team Total
        return 4
    logger.info(yellow(f"Unknown market name: {market_name}"))
    return 2


def _get_period_id(period_name: str, sport_id: int) -> int:
    """Get period id."""
    if period_name in ["Game", "Reg"]:
        return 0
    # Basketball, Baseball, Football and Soccer have halves and quarters
    if sport_id in [1, 3, 7, 9]:
        if period_name == "1H":
            return 1
        if period_name == "2H":
            return 2
        if period_name in ["1Q", "Q1"]:
            return 3
        if period_name in ["Q2"]:
            return 4
        if period_name in ["Q3"]:
            return 5
        if period_name in ["Q4"]:
            return 6
        raise ValueError(yellow(f"Unknown period name: {period_name}"))
    # Otherwise it's periods and sets
    if period_name == "Q1":
        return 1
    if period_name == "Q2":
        return 2
    if period_name == "Q3":
        return 3
    raise ValueError(yellow(f"Unknown period name: {period_name}"))


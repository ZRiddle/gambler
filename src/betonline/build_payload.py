from src.db import Line


def build_payload(line: Line, amount: float, use_free_play: bool = False) -> dict:
    """Build payload to place a bet."""
    value = 0
    if line.value is not None:
        value = float(line.value)
    over_under = 0
    if line.market == "Total":
        over_under = 1 if line.name == "Over" else 2
    return {
        "state": {
            "lines": [{
                "eventId": line.game_id,
                "marketId": 1,  # Always 1?
                "selectionId": line.outcome_id,
                "periodId": _get_period_id(line.period),
                "wagerType": _get_market_id(line.market),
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
                    "pitcherOption": -1,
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


def _get_market_id(market_name) -> int:
    """Get market id."""
    if market_name == "Spread":
        return 1
    if market_name == "MoneyLine":
        return 2
    if market_name == "Total":
        return 3
    raise ValueError(f"Unknown market name: {market_name}")


def _get_period_id(period_name: str) -> int:
    """Get period id."""
    if period_name == "Game":
        return 0
    if period_name == "1H":
        return 1
    if period_name == "2H":
        return 2
    if period_name == "1Q":
        return 3
    raise ValueError(f"Unknown period name: {period_name}")
